"""PyQt6-independent metronome audio engine generating real-time click sounds."""

from typing import Any, Optional

import numpy as np
import sounddevice as sd

from src.utils.logger import logger


def _query_native_samplerate(device: Optional[Any] = None) -> int:
    """Queries the native sample rate of the selected audio output device."""
    try:
        dev_arg = None if device in ("default", "", None) else device
        info = sd.query_devices(dev_arg, "output")
        sr = int(round(float(info.get("default_samplerate", 44100))))
        return sr if sr >= 8000 else 44100
    except Exception:
        return 44100


class MetronomeEngine:
    """Sounddevice-based low-latency metronome engine."""

    def __init__(self) -> None:
        self.bpm: int = 120
        self.beats_per_bar: int = 4
        self.current_beat: int = 0
        self.sr: int = _query_native_samplerate(None)
        self.output_device: Optional[Any] = None
        self.stream: Optional[sd.OutputStream] = None
        self.sample_pos: int = 0
        self.active_click: Optional[np.ndarray] = None
        self.click_pos: int = 0
        self.high_click: np.ndarray = self._make_click(1200.0, 0.035)
        self.low_click: np.ndarray = self._make_click(800.0, 0.035)

    def _make_click(self, freq: float, duration: float) -> np.ndarray:
        t = np.linspace(0.0, duration, int(self.sr * duration), False)
        return (np.sin(2.0 * np.pi * freq * t) * np.exp(-t * 85.0) * 0.45).astype(np.float32)

    def _audio_callback(
        self, outdata: np.ndarray, frames: int, time_info: Any, status: Any
    ) -> None:
        # perf-hotpath: real-time metronome audio stream callback
        outdata.fill(0)
        samples_per_beat = max(1, int(self.sr * 60.0 / max(30, self.bpm)))
        for i in range(frames):
            if self.sample_pos <= 0:
                self.current_beat = (self.current_beat % self.beats_per_bar) + 1
                self.active_click = self.high_click if self.current_beat == 1 else self.low_click
                self.click_pos = 0
                self.sample_pos = samples_per_beat
            if self.active_click is not None and self.click_pos < len(self.active_click):
                outdata[i, 0] = self.active_click[self.click_pos]
                self.click_pos += 1
            self.sample_pos -= 1

    def start(self, device: Optional[Any] = None) -> None:
        if device is not None:
            self.output_device = device
        if self.stream is not None:
            self.stop()
        self.sr = _query_native_samplerate(self.output_device)
        self.high_click = self._make_click(1200.0, 0.035)
        self.low_click = self._make_click(800.0, 0.035)
        self.current_beat = 0
        self.sample_pos = 0
        try:
            self.stream = sd.OutputStream(
                samplerate=self.sr,
                device=None if self.output_device in ("default", "", None) else self.output_device,
                channels=1,
                dtype="float32",
                blocksize=1024,
                callback=self._audio_callback,
            )
            self.stream.start()
        except Exception as exc:
            logger.error(f"Failed to start metronome: {exc}")
            self.stream = None

    def stop(self) -> None:
        if self.stream is not None:
            try:
                self.stream.stop()
                self.stream.close()
            except Exception as exc:
                logger.warn(f"Metronome stop warning: {exc}")
            self.stream = None
