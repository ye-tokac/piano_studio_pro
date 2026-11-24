"""Otomatik el nota bırakma zamanlayıcıları ile adım geçiş zamanlayıcılarını ayıran yönetici.

AGENTS.md §3.7 kuralına göre otomatik elin nota bırakma zamanlayıcıları
(`note_release_timers`) ile adım ilerletme zamanlayıcıları (`step_timers`) asla
aynı listede karıştırılmaz; mod veya sekme değişiminde asılı nota bırakılmaz.
"""

from typing import Any, Callable, Dict, Iterable, List, Optional, Set

from src.utils.logger import SessionLogger


class AutoHandScheduler:
    """Adım zamanlayıcıları ve otomatik el nota serbest bırakma yaşam döngüsü."""

    def __init__(
        self,
        note_trigger_cb: Callable[[int, bool, int], None],
        is_user_holding_cb: Callable[[int], bool],
        timer_factory: Optional[Callable[[], Any]] = None,
        parent: Any = None,
    ) -> None:
        self._note_trigger_cb = note_trigger_cb
        self._is_user_holding_cb = is_user_holding_cb
        self._timer_factory = timer_factory
        self._parent = parent

        self.step_timers: List[Any] = []
        self.note_release_timers: Dict[int, Any] = {}
        self.active_auto_notes: Set[int] = set()
        self._note_tokens: Dict[int, int] = {}

    def _create_single_shot_timer(self) -> Any:
        if self._timer_factory is not None:
            t = self._timer_factory()
        else:
            from PyQt6.QtCore import QTimer

            t = QTimer(self._parent)
        t.setSingleShot(True)
        return t

    def _safe_stop_timer(self, timer: Any, context: str) -> None:
        try:
            timer.stop()
        except RuntimeError as exc:
            SessionLogger.log_event("edu_timer_stop_error", {"context": context, "error": str(exc)})

    def clear_step_timers(self) -> None:
        """Yalnızca adım geçiş / ipucu zamanlayıcılarını iptal eder."""
        for timer in list(self.step_timers):
            self._safe_stop_timer(timer, "clear_step_timers")
        self.step_timers.clear()

    def schedule_step_callback(self, delay_ms: int, callback: Callable[[], None]) -> Any:
        """Tek seferlik bir adım geçiş veya kulak eğitimi zamanlayıcısı planlar."""
        timer = self._create_single_shot_timer()

        def _wrapped() -> None:
            if timer in self.step_timers:
                self.step_timers.remove(timer)
            callback()

        timer.timeout.connect(_wrapped)
        self.step_timers.append(timer)
        timer.start(max(1, int(delay_ms)))
        return timer

    def trigger_auto_notes(
        self,
        auto_notes: Iterable[int],
        durs_dict: Dict[int, float],
        vels_dict: Dict[int, int],
        speed_ratio: float,
    ) -> None:
        """Otomatik el notalarını tetikler ve her nota için izole bırakma zamanlayıcısı kurar."""
        safe_speed = max(0.1, float(speed_ratio))
        for note in sorted(auto_notes):
            raw_dur = float(durs_dict.get(note, 0.35))
            vel_n = int(vels_dict.get(note, 78))
            scaled_ms = max(80, int((raw_dur / safe_speed) * 1000))

            tok = self._note_tokens.get(note, 0) + 1
            self._note_tokens[note] = tok

            old_timer = self.note_release_timers.pop(note, None)
            if old_timer is not None:
                self._safe_stop_timer(old_timer, "retrigger_auto_note")

            if note in self.active_auto_notes:
                self._note_trigger_cb(note, False, 0)

            self.active_auto_notes.add(note)
            self._note_trigger_cb(note, True, vel_n)

            timer = self._create_single_shot_timer()

            def _release_auto_note(
                target_note: int = note,
                expected_tok: int = tok,
                bound_timer: Any = timer,
            ) -> None:
                if self.note_release_timers.get(target_note) is bound_timer:
                    self.note_release_timers.pop(target_note, None)
                if self._note_tokens.get(target_note) == expected_tok:
                    self.active_auto_notes.discard(target_note)
                    if not self._is_user_holding_cb(target_note):
                        self._note_trigger_cb(target_note, False, 0)

            timer.timeout.connect(_release_auto_note)
            self.note_release_timers[note] = timer
            timer.start(max(1, int(scaled_ms)))

    def release_all_auto_notes(self) -> None:
        """Tüm aktif otomatik el notalarını ve bırakma zamanlayıcılarını temizler."""
        for timer in list(self.note_release_timers.values()):
            self._safe_stop_timer(timer, "release_all_auto_notes")
        self.note_release_timers.clear()

        for note in list(self.active_auto_notes):
            self.active_auto_notes.discard(note)
            self._note_tokens[note] = self._note_tokens.get(note, 0) + 1
            if not self._is_user_holding_cb(note):
                self._note_trigger_cb(note, False, 0)

    def release_all(self) -> None:
        """Hem adım zamanlayıcılarını hem otomatik el notalarını temizler."""
        self.clear_step_timers()
        self.release_all_auto_notes()
