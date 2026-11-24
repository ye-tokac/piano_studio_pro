"""rtmidi giriş/çıkış port yönetimi ve iş parçacığı güvenli ham MIDI gönderimi."""

from __future__ import annotations

import threading
from typing import Any, Callable, Optional

import rtmidi

from src.utils.constants import IS_LINUX
from src.utils.logger import logger


class MidiIOManager:
    """Harici ve sanal MIDI portlarının yaşam döngüsünü yönetir."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self.midi_out: Optional[Any] = None
        self.virtual_midi_out: Optional[Any] = None
        self.midi_in: Optional[Any] = None

    def init_outputs(self) -> None:
        if IS_LINUX:
            try:
                self.virtual_midi_out = rtmidi.MidiOut()
                self.virtual_midi_out.open_virtual_port("PianoStudio_Out")
            except Exception as exc:
                logger.info(f"Sanal MIDI çıkışı açılamadı: {exc}")
        try:
            self.midi_out = rtmidi.MidiOut()
        except Exception as exc:
            logger.info(f"MIDI çıkış sürücüsü başlatılamadı: {exc}")
            self.midi_out = None

    def get_output_ports(self) -> list[str]:
        ports = ["Virtual (Carla - PianoStudio_Out)"] if IS_LINUX else ["Yok (Dahili Sürücü)"]
        if self.midi_out is not None:
            try:
                ports.extend(self.midi_out.get_ports())
            except Exception as exc:
                logger.info(f"MIDI çıkış portları alınamadı: {exc}")
        return ports

    def select_output_port(self, port_text: str) -> None:
        if not port_text or self.midi_out is None:
            return
        try:
            if self.midi_out.is_port_open():
                self.midi_out.close_port()
            if not port_text.startswith("Virtual") and not port_text.startswith("Yok"):
                ports = self.midi_out.get_ports()
                if port_text in ports:
                    self.midi_out.open_port(ports.index(port_text))
        except Exception as exc:
            logger.warn(f"MIDI çıkış portu seçilemedi ({port_text}): {exc}")

    def send_raw_midi(self, msg: list[int]) -> None:
        with self._lock:
            try:
                if self.midi_out is not None and self.midi_out.is_port_open():
                    self.midi_out.send_message(msg)
                elif self.virtual_midi_out is not None:
                    self.virtual_midi_out.send_message(msg)
            except Exception as exc:
                logger.info(f"Ham MIDI gönderim uyarısı: {exc}")

    def get_input_ports(self, callback: Optional[Callable] = None) -> list[str]:
        if self.midi_in is None:
            try:
                self.midi_in = rtmidi.MidiIn()
                if callback is not None:
                    self.midi_in.set_callback(callback)
            except Exception as exc:
                logger.info(f"MIDI giriş sürücüsü başlatılamadı: {exc}")
                self.midi_in = None
        ports = ["Yok"]
        if self.midi_in is not None:
            try:
                ports.extend(self.midi_in.get_ports())
            except Exception as exc:
                logger.info(f"MIDI giriş portları alınamadı: {exc}")
        return ports

    def select_input_port(self, port_name: str) -> None:
        if self.midi_in is None:
            return
        try:
            self.midi_in.close_port()
            if port_name and port_name != "Yok":
                ports = self.midi_in.get_ports()
                if port_name in ports:
                    self.midi_in.open_port(ports.index(port_name))
        except Exception as exc:
            logger.warn(f"MIDI giriş portu açılamadı ({port_name}): {exc}")

    def close_all(self) -> None:
        for port_obj in (self.midi_in, self.midi_out, self.virtual_midi_out):
            if port_obj is not None:
                try:
                    port_obj.close_port()
                except Exception as exc:
                    logger.info(f"MIDI portu kapatılırken uyarı: {exc}")
