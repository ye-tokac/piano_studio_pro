"""Zaman çizelgesi tabanlı MIDI/MusicXML olay oynatıcı (SequencerPlayer)."""

import copy
import threading
import time
from typing import Dict, List, Optional

from PyQt6.QtCore import QObject, pyqtSignal


class SequencerPlayer(QObject):
    """Parça olaylarını tempo oranına göre gerçek zamanlı olarak yayan sıralayıcı."""

    note_event = pyqtSignal(int, bool, int)
    finger_event = pyqtSignal(int, int)
    cc_event = pyqtSignal(int, int)
    playback_finished = pyqtSignal()

    def __init__(self) -> None:
        super().__init__()
        self._stop_flag: bool = False
        self._pause_requested: bool = False
        self._thread: Optional[threading.Thread] = None
        self.speed_ratio: float = 1.0
        self.is_paused: bool = False
        self.paused_at_sec: float = 0.0
        self._run_start_t: float = 0.0
        self._cached_events: List[dict] = []

    def is_playing(self) -> bool:
        return bool(self._thread and self._thread.is_alive() and not self._stop_flag)

    def get_current_piece_time(self) -> float:
        if self.is_playing():
            return max(0.0, (time.perf_counter() - self._run_start_t) * self.speed_ratio)
        return self.paused_at_sec

    def start_playback(
        self, events: List[dict], speed_ratio: float = 1.0, start_offset: float = 0.0
    ) -> None:
        self.stop_playback(reset_pause=True)
        if not events:
            return
        self.speed_ratio = max(0.1, float(speed_ratio))
        self.paused_at_sec = max(0.0, float(start_offset))
        self.is_paused = False
        self._stop_flag = False
        self._pause_requested = False
        sorted_ev = sorted(
            copy.deepcopy(events),
            key=lambda x: (
                x["time"],
                0 if x["type"] == "note_off" else (1 if x["type"] == "cc" else 2),
            ),
        )
        self._cached_events = sorted_ev
        self._thread = threading.Thread(
            target=self._run,
            args=(sorted_ev, self.speed_ratio, self.paused_at_sec),
            daemon=True,
        )
        self._thread.start()

    def pause_playback(self) -> float:
        if self.is_playing():
            self.paused_at_sec = self.get_current_piece_time()
            self.is_paused = True
            self._pause_requested = True
            self._stop_flag = True
            if self._thread and self._thread.is_alive():
                self._thread.join(timeout=0.025)
            self._thread = None
        return self.paused_at_sec

    def resume_playback(self, speed_ratio: Optional[float] = None) -> float:
        if not self._cached_events:
            return 0.0
        ratio = speed_ratio if speed_ratio is not None else self.speed_ratio
        offset = self.paused_at_sec
        self.start_playback(self._cached_events, speed_ratio=ratio, start_offset=offset)
        return offset

    def stop_playback(self, reset_pause: bool = True) -> None:
        self._pause_requested = False
        self._stop_flag = True
        if reset_pause:
            self.is_paused = False
            self.paused_at_sec = 0.0
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=0.025)
        self._thread = None

    def _run(
        self, events: List[dict], speed_ratio: float, start_offset: float = 0.0
    ) -> None:
        start_t = time.perf_counter() - (start_offset / speed_ratio)
        self._run_start_t = start_t
        n_ev = len(events)
        idx = 0
        last_cc_before_offset: Dict[int, int] = {}
        while idx < n_ev and events[idx]["time"] < start_offset - 0.005:
            if events[idx]["type"] == "cc":
                last_cc_before_offset[events[idx]["cc"]] = events[idx]["val"]
            idx += 1
        for cc_num, cc_val in last_cc_before_offset.items():
            if not self._stop_flag:
                self.cc_event.emit(cc_num, cc_val)
        while (
            idx < n_ev
            and events[idx]["type"] == "note_off"
            and abs(events[idx]["time"] - start_offset) <= 0.01
        ):
            idx += 1

        while idx < n_ev and not self._stop_flag:
            target_t = events[idx]["time"] / speed_ratio
            while not self._stop_flag:
                rem = target_t - (time.perf_counter() - start_t)
                if rem <= 0.0004:
                    break
                time.sleep(min(0.0025, rem * 0.8))
            if self._stop_flag:
                return
            now_elapsed = time.perf_counter() - start_t
            while (
                idx < n_ev
                and not self._stop_flag
                and (events[idx]["time"] / speed_ratio) <= now_elapsed + 0.0015
            ):
                ev = events[idx]
                etype = ev["type"]
                if etype == "note_on":
                    f_num = int(ev.get("finger", 0) or 0)
                    if f_num:
                        self.finger_event.emit(ev["note"], f_num)
                    self.note_event.emit(ev["note"], True, ev["vel"])
                elif etype == "note_off":
                    self.finger_event.emit(ev["note"], 0)
                    self.note_event.emit(ev["note"], False, 0)
                elif etype == "cc":
                    self.cc_event.emit(ev["cc"], ev["val"])
                idx += 1
        if not self._stop_flag and not self._pause_requested:
            self.is_paused = False
            self.paused_at_sec = 0.0
            self.playback_finished.emit()
