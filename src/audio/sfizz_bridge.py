"""Bridge that captures SFZ Engine (sfizz_jack) audio and routes it through the Pedalboard effect chain."""

from collections import deque
import os
import shutil
import subprocess
import sys
import threading
from typing import Any, Optional

import numpy as np
import sounddevice as sd

from src.audio.pedalboard_rack import PedalboardMasterRack
from src.utils.logger import logger


class SfizzPedalboardBridge:
    """
    Bridge that captures sfizz audio with 100% isolation via a PipeWire/PulseAudio
    virtual null-sink or JACK ports when the SFZ Engine (sfizz_jack) is active,
    processes it through the Spotify Pedalboard effect chain, and sends it to the
    physical audio output.
    """

    SINK_NAME: str = "PianoStudioPro_SFZ_FX_Sink"

    def __init__(self, fx_rack: PedalboardMasterRack) -> None:
        self.fx_rack: PedalboardMasterRack = fx_rack
        self.sr: int = 48000
        self.blocksize: int = 1024
        self.stream: Optional[sd.Stream] = None
        self.parec_proc: Optional[subprocess.Popen] = None
        self.pacat_proc: Optional[subprocess.Popen] = None
        self.worker_thread: Optional[threading.Thread] = None
        self.null_sink_module_id: Optional[str] = None
        self.active: bool = False
        self.output_device: Any = None
        self._recorded_lock: threading.Lock = threading.Lock()
        self.recording_audio: bool = False
        self._recorded_queue: deque[np.ndarray] = deque()
        self._recorded_chunks: list[np.ndarray] = []

    def _drain_recorded_queue(self) -> None:
        with self._recorded_lock:
            while True:
                try:
                    self._recorded_chunks.append(self._recorded_queue.popleft())
                except IndexError:
                    break

    @property
    def recorded_chunks(self) -> list[np.ndarray]:
        self._drain_recorded_queue()
        return self._recorded_chunks

    @recorded_chunks.setter
    def recorded_chunks(self, value: list[np.ndarray]) -> None:
        with self._recorded_lock:
            self._recorded_queue.clear()
            self._recorded_chunks = list(value)

    def stop_recording(self) -> list[np.ndarray]:
        """Stops audio recording, drains queued blocks, and returns the recorded list."""
        self.recording_audio = False
        self._drain_recorded_queue()
        return self._recorded_chunks

    def _ensure_null_sink(self) -> bool:
        if not sys.platform.startswith("linux") or not shutil.which("pactl"):
            return False
        if self.null_sink_module_id is not None:
            return True
        try:
            out = subprocess.check_output(["pactl", "list", "short", "sinks"], text=True, stderr=subprocess.DEVNULL)
            if self.SINK_NAME in out:
                return True
            res = subprocess.run(
                [
                    "pactl", "load-module", "module-null-sink",
                    f"sink_name={self.SINK_NAME}",
                    "sink_properties=device.description=PianoStudioPro_SFZ_FX_Bus",
                    f"rate={self.sr}", "channels=2",
                ],
                capture_output=True, text=True,
            )
            if res.returncode == 0 and res.stdout.strip():
                self.null_sink_module_id = res.stdout.strip()
                return True
        except (OSError, subprocess.SubprocessError) as exc:
            logger.info(f"Failed to create PulseAudio null-sink: {exc}")
        return False

    def _remove_null_sink(self) -> None:
        if sys.platform.startswith("linux") and self.null_sink_module_id and shutil.which("pactl"):
            try:
                subprocess.run(["pactl", "unload-module", str(self.null_sink_module_id)], stderr=subprocess.DEVNULL)
            except (OSError, subprocess.SubprocessError) as exc:
                logger.info(f"Failed to remove PulseAudio null-sink: {exc}")
            self.null_sink_module_id = None

    def _find_monitor_input_device(self) -> Optional[int]:
        try:
            for idx, dev in enumerate(sd.query_devices()):
                if dev.get("max_input_channels", 0) >= 2:
                    name_l = str(dev.get("name", "")).lower()
                    if "pianostudiopro_sfz_fx" in name_l or self.SINK_NAME.lower() in name_l:
                        return idx
        except Exception as exc:
            logger.info(f"Failed to search monitor input device: {exc}")
        return None

    def _pipe_worker_loop(self) -> None:
        frame_bytes = self.blocksize * 2 * 4
        while self.active and self.parec_proc and self.parec_proc.poll() is None:
            try:
                if not self.parec_proc.stdout:
                    break
                raw = self.parec_proc.stdout.read(frame_bytes)
                if not raw or len(raw) < 8:
                    break
                n_frames = (len(raw) // 4) // 2
                if n_frames <= 0:
                    continue
                arr = np.frombuffer(raw[: n_frames * 8], dtype=np.float32).reshape(n_frames, 2)
                mix_l = arr[:, 0].copy()
                mix_r = arr[:, 1].copy()
                self.fx_rack.process_stereo_inplace(mix_l, mix_r, reset=False)
                np.clip(mix_l, -0.98, 0.98, out=mix_l)
                np.clip(mix_r, -0.98, 0.98, out=mix_r)
                out_arr = np.column_stack((mix_l, mix_r)).astype(np.float32)
                if self.recording_audio:
                    self._recorded_queue.append(out_arr.copy())
                if self.pacat_proc and self.pacat_proc.poll() is None and self.pacat_proc.stdin:
                    self.pacat_proc.stdin.write(out_arr.tobytes())
                    self.pacat_proc.stdin.flush()
            except (OSError, ValueError):
                break

    def _sd_callback(self, indata: Any, outdata: Any, frames: int, _time_info: Any, _status: Any) -> None:
        # perf-hotpath: real-time audio stream callback (no locks or file I/O)
        if indata is None or frames <= 0:
            outdata.fill(0)
            return
        mix_l = indata[:, 0].astype(np.float32, copy=True)
        mix_r = (indata[:, 1] if indata.shape[1] > 1 else indata[:, 0]).astype(np.float32, copy=True)
        self.fx_rack.process_stereo_inplace(mix_l, mix_r, reset=False)
        np.clip(mix_l, -0.98, 0.98, out=outdata[:, 0])
        np.clip(mix_r, -0.98, 0.98, out=outdata[:, 1])
        if self.recording_audio:
            self._recorded_queue.append(outdata.copy())

    def _try_start_pulse_pipe(self, pa_sink: Optional[str]) -> bool:
        """Starts the low-latency FX bridge on Linux using a parec/pacat pipeline."""
        if not (shutil.which("parec") and shutil.which("pacat")):
            return False
        try:
            parec_cmd = [
                "parec", f"--device={self.SINK_NAME}.monitor", "--format=float32le",
                f"--rate={self.sr}", "--channels=2", "--latency-msec=15",
            ]
            pacat_cmd = [
                "pacat", "--playback", "--format=float32le",
                f"--rate={self.sr}", "--channels=2", "--latency-msec=15",
            ]
            if pa_sink:
                pacat_cmd.append(f"--device={pa_sink}")
            self.parec_proc = subprocess.Popen(parec_cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, bufsize=self.blocksize * 8)
            self.pacat_proc = subprocess.Popen(pacat_cmd, stdin=subprocess.PIPE, stderr=subprocess.DEVNULL, bufsize=self.blocksize * 8)
            self.active = True
            self.worker_thread = threading.Thread(target=self._pipe_worker_loop, daemon=True)
            self.worker_thread.start()
            return True
        except (OSError, subprocess.SubprocessError) as exc:
            logger.info(f"Failed to start parec/pacat FX bridge: {exc}")
            self.stop()
            return False

    def start(self, device: Any = None, pa_sink: Optional[str] = None) -> bool:
        self.stop()
        self.output_device = device
        self.fx_rack.set_samplerate(self.sr)

        if sys.platform.startswith("linux"):
            self._ensure_null_sink()
            if self._try_start_pulse_pipe(pa_sink):
                return True
            os.environ["PIPEWIRE_NODE"] = "PianoStudioPro_FX_Bridge"
            os.environ["PULSE_PROP_application.name"] = "PianoStudioPro_FX_Bridge"
        try:
            in_dev = self._find_monitor_input_device()
            out_dev = None if device in ("default", "", None) else device
            self.stream = sd.Stream(
                samplerate=self.sr, device=(in_dev, out_dev), channels=2,
                dtype="float32", blocksize=self.blocksize, latency="low", callback=self._sd_callback,
            )
            self.stream.start()
            self.active = True
            return True
        except Exception as exc:
            logger.info(f"Failed to start sounddevice FX bridge: {exc}")
            self.stream = None
            self.active = False
            return False

    @staticmethod
    def _terminate_proc(proc: Optional[subprocess.Popen], close_stdin: bool = False) -> None:
        if proc is None:
            return
        try:
            if close_stdin and proc.stdin:
                proc.stdin.close()
            proc.terminate()
            proc.wait(timeout=0.3)
        except (OSError, subprocess.SubprocessError) as exc:
            logger.info(f"Warning while terminating subprocess: {exc}")

    def stop(self) -> None:
        self.active = False
        self._terminate_proc(self.parec_proc, close_stdin=False)
        self.parec_proc = None
        self._terminate_proc(self.pacat_proc, close_stdin=True)
        self.pacat_proc = None
        if self.stream is not None:
            try:
                self.stream.stop()
                self.stream.close()
            except Exception as exc:
                logger.info(f"Warning while closing sounddevice FX stream: {exc}")
            self.stream = None
        self._drain_recorded_queue()

    def shutdown(self) -> None:
        self.stop()
        self._remove_null_sink()
