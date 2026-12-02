"""rtmidi input/output port management and thread-safe raw MIDI transmission."""

from __future__ import annotations

import threading
from typing import Any, Callable, Optional

import rtmidi

from src.utils.constants import IS_LINUX
from src.utils.logger import logger


class MidiIOManager:
    """Manages the lifecycle of external and virtual MIDI ports."""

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
                logger.info(f"Could not open virtual MIDI output: {exc}")
        try:
            self.midi_out = rtmidi.MidiOut()
        except Exception as exc:
            logger.info(f"Could not initialize MIDI output driver: {exc}")
            self.midi_out = None

    def get_output_ports(self) -> list[str]:
        ports = ["Virtual (Carla - PianoStudio_Out)"] if IS_LINUX else ["None (Internal Driver)"]
        if self.midi_out is not None:
            try:
                ports.extend(self.midi_out.get_ports())
            except Exception as exc:
                logger.info(f"Could not retrieve MIDI output ports: {exc}")
        return ports

    def select_output_port(self, port_text: str) -> None:
        if not port_text or self.midi_out is None:
            return
        try:
            if self.midi_out.is_port_open():
                self.midi_out.close_port()
            if not port_text.startswith("Virtual") and not port_text.startswith("None") and not port_text.startswith("Yok"):
                ports = self.midi_out.get_ports()
                if port_text in ports:
                    self.midi_out.open_port(ports.index(port_text))
        except Exception as exc:
            logger.warn(f"Could not select MIDI output port ({port_text}): {exc}")

    def send_raw_midi(self, msg: list[int]) -> None:
        with self._lock:
            try:
                if self.midi_out is not None and self.midi_out.is_port_open():
                    self.midi_out.send_message(msg)
                elif self.virtual_midi_out is not None:
                    self.virtual_midi_out.send_message(msg)
            except Exception as exc:
                logger.info(f"Raw MIDI send warning: {exc}")

    def get_input_ports(self, callback: Optional[Callable] = None) -> list[str]:
        if self.midi_in is None:
            try:
                self.midi_in = rtmidi.MidiIn()
                if callback is not None:
                    self.midi_in.set_callback(callback)
            except Exception as exc:
                logger.info(f"Could not initialize MIDI input driver: {exc}")
                self.midi_in = None
        ports = ["None"]
        if self.midi_in is not None:
            try:
                ports.extend(self.midi_in.get_ports())
            except Exception as exc:
                logger.info(f"Could not retrieve MIDI input ports: {exc}")
        return ports

    def select_input_port(self, port_name: str) -> None:
        if self.midi_in is None:
            return
        try:
            self.midi_in.close_port()
            if port_name and port_name not in ("None", "Yok"):
                ports = self.midi_in.get_ports()
                if port_name in ports:
                    self.midi_in.open_port(ports.index(port_name))
        except Exception as exc:
            logger.warn(f"Could not open MIDI input port ({port_name}): {exc}")

    def close_all(self) -> None:
        for port_obj in (self.midi_in, self.midi_out, self.virtual_midi_out):
            if port_obj is not None:
                try:
                    port_obj.close_port()
                except Exception as exc:
                    logger.info(f"Warning while closing MIDI port: {exc}")
