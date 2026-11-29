"""Ses çıkış tarama, PipeWire/PulseAudio yönlendirme ve sfizz süreç yöneticisi (PyQt6 bağımsız)."""

from __future__ import annotations

import os
import shutil
import subprocess
from typing import Any, Optional

import sounddevice as sd

from src.audio.sfizz_bridge import SfizzPedalboardBridge
from src.utils.constants import IS_LINUX, SFIZZ_LOG_PATH
from src.utils.logger import logger

DEFAULT_AUDIO_LABEL: str = "🔊 Sistem Varsayılan Ses Çıkışı (Otomatik)"


def scan_unified_audio_outputs() -> dict[str, dict[str, Any]]:
    """Linux PipeWire veya Windows/macOS sounddevice çıkış aygıtlarını tarar."""
    outputs: dict[str, dict[str, Any]] = {
        DEFAULT_AUDIO_LABEL: {"pa_sink": None, "pw_left": None, "pw_right": None, "sd_dev": None}
    }
    if IS_LINUX:
        pw_ports: list[str] = []
        if shutil.which("pw-link"):
            try:
                out = subprocess.check_output(["pw-link", "-i"], text=True, stderr=subprocess.DEVNULL)
                pw_ports = [line.strip() for line in out.splitlines() if line.strip()]
            except (OSError, subprocess.SubprocessError) as exc:
                logger.info(f"PipeWire port scan skipped: {exc}")
        grouped: dict[str, list[str]] = {}
        for port in pw_ports:
            if ":" not in port or "PianoStudioPro_SFZ" in port or "Midi-Bridge" in port:
                continue
            node, port_name = port.split(":", 1)
            if any(k in port_name.lower() for k in ["playback", "in", "input", "fl", "fr"]):
                grouped.setdefault(node, []).append(port)
        for node, p_list in grouped.items():
            left = next((x for x in p_list if any(x.lower().endswith(s) for s in ["_fl", "_1", "left", "in_1", "input_1"])), None)
            right = next((x for x in p_list if any(x.lower().endswith(s) for s in ["_fr", "_2", "right", "in_2", "input_2"])), None)
            if not left and len(p_list) >= 2:
                left, right = p_list[0], p_list[1]
            elif left and not right:
                right = left
            if left and right:
                pa_sink = node if ("alsa_output" in node or "bluez" in node) else None
                outputs[f"🔈 {node}"] = {"pa_sink": pa_sink, "pw_left": left, "pw_right": right, "sd_dev": None}
        return outputs

    try:
        for idx, dev in enumerate(sd.query_devices()):
            if dev["max_output_channels"] >= 2:
                outputs[f"🔈 [{idx}] {dev['name']}"] = {"pa_sink": None, "pw_left": None, "pw_right": None, "sd_dev": idx}
    except Exception as exc:
        logger.info(f"Failed to scan sounddevice output devices: {exc}")
    return outputs


def apply_pulse_default_sink(pa_sink: Optional[str]) -> None:
    """Linux üzerinde varsayılan PulseAudio/PipeWire çıkışını ayarlar."""
    if IS_LINUX and pa_sink and shutil.which("pactl"):
        try:
            subprocess.run(["pactl", "set-default-sink", pa_sink], stderr=subprocess.DEVNULL, check=False)
        except OSError as exc:
            logger.info(f"Failed to set PulseAudio default sink: {exc}")


def get_pulse_default_monitor() -> Optional[str]:
    """Linux varsayılan ses çıkışının monitor kaynağını döner."""
    if not shutil.which("pactl"):
        return None
    try:
        res = subprocess.run(["pactl", "get-default-sink"], capture_output=True, text=True, check=False)
        if res.returncode == 0 and res.stdout.strip():
            return f"{res.stdout.strip()}.monitor"
    except (OSError, subprocess.SubprocessError) as exc:
        logger.info(f"Failed to read PulseAudio monitor source: {exc}")
    return None


class SfizzProcessManager:
    """Harici `sfizz_jack` sürecini, log dosyasını ve PipeWire/Pedalboard bağlantılarını yönetir."""

    def __init__(self, fx_bridge: Optional[SfizzPedalboardBridge] = None) -> None:
        self.fx_bridge: Optional[SfizzPedalboardBridge] = fx_bridge
        self.process: Optional[subprocess.Popen] = None
        self.log_file: Any = None

    def is_running(self) -> bool:
        return self.process is not None and self.process.poll() is None

    def stop_cleanly(self) -> None:
        if self.fx_bridge is not None:
            self.fx_bridge.stop()
        if self.process is not None:
            try:
                self.process.terminate()
                self.process.wait(timeout=0.5)
            except (OSError, subprocess.SubprocessError) as exc:
                logger.info(f"Warning while stopping sfizz process: {exc}")
            self.process = None
        if self.log_file is not None:
            try:
                self.log_file.close()
            except OSError as exc:
                logger.info(f"Warning while closing sfizz log file: {exc}")
            self.log_file = None

    def start(self, sfz_path: str, audio_info: dict[str, Any]) -> None:
        """`sfizz_jack` sürecini Pedalboard köprüsü ile başlatır."""
        if self.fx_bridge is not None:
            self.fx_bridge.start(device=audio_info.get("sd_dev"), pa_sink=audio_info.get("pa_sink"))
        sfz_env = os.environ.copy()
        if IS_LINUX and self.fx_bridge is not None:
            sfz_env["PULSE_SINK"] = SfizzPedalboardBridge.SINK_NAME
            sfz_env["PIPEWIRE_TARGET"] = SfizzPedalboardBridge.SINK_NAME
        cmd = (
            ["pw-jack", "sfizz_jack", "--client_name", "PianoStudioPro_SFZ", sfz_path]
            if shutil.which("pw-jack")
            else ["sfizz_jack", "--client_name", "PianoStudioPro_SFZ", sfz_path]
        )
        self.log_file = open(SFIZZ_LOG_PATH, "w", encoding="utf-8")
        self.process = subprocess.Popen(cmd, stdout=self.log_file, stderr=subprocess.STDOUT, env=sfz_env)

    @staticmethod
    def read_error_tail() -> str:
        if not os.path.exists(SFIZZ_LOG_PATH):
            return ""
        try:
            with open(SFIZZ_LOG_PATH, "r", encoding="utf-8", errors="ignore") as handle:
                return handle.read().strip()[-400:]
        except OSError as exc:
            logger.info(f"Failed to read sfizz log tail: {exc}")
            return ""

    def route_through_pedalboard_bridge(self, audio_info: dict[str, Any]) -> bool:
        """PipeWire üzerinde sfizz ses çıkışını Pedalboard köprüsüne veya hedef çıkışa bağlar."""
        if not (IS_LINUX and self.is_running()):
            return False
        bridge_ok = False
        if self.fx_bridge is not None:
            bridge_ok = (
                True
                if self.fx_bridge.active
                else self.fx_bridge.start(device=audio_info.get("sd_dev"), pa_sink=audio_info.get("pa_sink"))
            )
        if not shutil.which("pw-link"):
            return False
        try:
            in_ports = [
                line.strip()
                for line in subprocess.check_output(["pw-link", "-i"], text=True, stderr=subprocess.DEVNULL).splitlines()
                if line.strip()
            ]
            out_ports = [
                line.strip()
                for line in subprocess.check_output(["pw-link", "-o"], text=True, stderr=subprocess.DEVNULL).splitlines()
                if line.strip()
            ]
            sfz_out_l = next((p for p in out_ports if "PianoStudioPro_SFZ" in p and any(p.endswith(s) for s in ["output_1", "out_1", "_fl"])), "PianoStudioPro_SFZ:output_1")
            sfz_out_r = next((p for p in out_ports if "PianoStudioPro_SFZ" in p and any(p.endswith(s) for s in ["output_2", "out_2", "_fr"])), "PianoStudioPro_SFZ:output_2")

            sink_in_l = next((p for p in in_ports if SfizzPedalboardBridge.SINK_NAME in p and any(p.endswith(s) for s in ["playback_FL", "input_1", "in_1", "_fl"])), None)
            sink_in_r = next((p for p in in_ports if SfizzPedalboardBridge.SINK_NAME in p and any(p.endswith(s) for s in ["playback_FR", "input_2", "in_2", "_fr"])), None)
            if not sink_in_l:
                sink_in_l = next((p for p in in_ports if "PianoStudioPro_FX_Bridge" in p and any(p.endswith(s) for s in ["input_1", "in_1", "_fl", "capture_1"])), None)
                sink_in_r = next((p for p in in_ports if "PianoStudioPro_FX_Bridge" in p and any(p.endswith(s) for s in ["input_2", "in_2", "_fr", "capture_2"])), None)

            if bridge_ok and sink_in_l and sink_in_r:
                for port in in_ports:
                    if port not in (sink_in_l, sink_in_r):
                        subprocess.run(["pw-link", "-d", sfz_out_l, port], stderr=subprocess.DEVNULL, check=False)
                        subprocess.run(["pw-link", "-d", sfz_out_r, port], stderr=subprocess.DEVNULL, check=False)
                subprocess.run(["pw-link", sfz_out_l, sink_in_l], stderr=subprocess.DEVNULL, check=False)
                subprocess.run(["pw-link", sfz_out_r, sink_in_r], stderr=subprocess.DEVNULL, check=False)
                return True
            if audio_info.get("pw_left") and audio_info.get("pw_right"):
                subprocess.run(["pw-link", sfz_out_l, audio_info["pw_left"]], stderr=subprocess.DEVNULL, check=False)
                subprocess.run(["pw-link", sfz_out_r, audio_info["pw_right"]], stderr=subprocess.DEVNULL, check=False)
        except (OSError, subprocess.SubprocessError) as exc:
            logger.info(f"Failed to complete sfizz PipeWire routing: {exc}")
        return False

    @staticmethod
    def connect_midi_via_pipewire() -> None:
        if not shutil.which("pw-link"):
            return
        try:
            out_links = subprocess.check_output(["pw-link", "-o"], text=True).splitlines()
            in_links = subprocess.check_output(["pw-link", "-i"], text=True).splitlines()
            midi_src = next((l for l in out_links if "PianoStudio_Out" in l), None)
            midi_dst = next((l for l in in_links if "PianoStudioPro_SFZ" in l and "input" in l), None)
            if midi_src and midi_dst:
                subprocess.run(["pw-link", midi_src.strip(), midi_dst.strip()], stderr=subprocess.DEVNULL, check=False)
        except (OSError, subprocess.SubprocessError) as exc:
            logger.info(f"Failed to connect sfizz MIDI via PipeWire: {exc}")
