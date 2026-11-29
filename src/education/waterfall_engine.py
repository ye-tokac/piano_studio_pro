"""Şelale (Waterfall) eğitim modunun arayüzden bağımsız zamanlama ve durum makinesi."""

from typing import Dict, List, Optional, Set, Tuple

from src.education.ab_loop_manager import (
    compute_loop_indices_and_end_sec,
    compute_speed_trainer_bump,
)
from src.education.classical_engine import split_step_by_hand_index
from src.education.waterfall_types import (
    WaterfallActions,
    WaterfallConfig,
    build_waterfall_note_bars,
    make_hit_record,
)
from src.utils.i18n import t
from src.utils.music_theory import midi_to_spn


class WaterfallEngine:
    """Şelale akışı için saf Python ritim, bekleme, A-B döngü ve vuruş değerlendirme motoru."""

    def __init__(self) -> None:
        self.piece_data: Optional[dict] = None
        self.is_running: bool = False
        self.is_paused: bool = False
        self.current_sec: float = 0.0
        self.total_sec: float = 1.0
        self.step_idx: int = 0
        self.triggered_event_indices: Set[int] = set()
        self.waiting_for_user: bool = False
        self.satisfied_notes_in_step: Set[int] = set()
        self.waiting_target_notes: Set[int] = set()
        self.waiting_target_pedals: Set[str] = set()
        self.active_user_notes: Set[int] = set()
        self.wrong_user_notes: Set[int] = set()

    def load_piece_data(self, piece_data: Optional[dict]) -> Tuple[List[dict], List[dict], float, int]:
        """Yeni parçayı yükler, durumu sıfırlar ve tuval verilerini döner."""
        self.stop_and_reset()
        self.piece_data = piece_data
        if not piece_data or not piece_data.get("events"):
            self.total_sec = 1.0
            return [], [], 1.0, 2

        note_bars, total_sec = build_waterfall_note_bars(piece_data)
        self.total_sec = total_sec
        total_steps = max(2, len(piece_data.get("steps", [])))
        return note_bars, piece_data.get("pedal_spans", []), total_sec, total_steps

    def clear_waiting_state(self) -> None:
        """Mod veya el değişiminde aktif bekleme durumunu sıfırlar."""
        self.waiting_for_user = False
        self.satisfied_notes_in_step.clear()
        self.waiting_target_notes.clear()
        self.waiting_target_pedals.clear()

    def stop_and_reset(self) -> WaterfallActions:
        """Akışı durdurur, zamanı ve hedef durumlarını başa sarar."""
        self.is_running = False
        self.is_paused = False
        self.current_sec = 0.0
        self.step_idx = 0
        self.triggered_event_indices.clear()
        self.clear_waiting_state()
        self.wrong_user_notes.clear()
        return WaterfallActions(clean_hanging_voices=True, clear_piano_highlights=True)

    def prepare_resume_if_ended(self) -> None:
        """Parça sonuna ulaşılmışsa yeniden başlatmadan önce konumu başa alır."""
        if not self.is_running:
            self.is_running = True
            if self.current_sec >= self.total_sec - 0.1:
                self.current_sec = 0.0
                self.step_idx = 0
                self.triggered_event_indices.clear()
        self.is_paused = False

    def seek_by_delta(self, delta_sec: float) -> WaterfallActions:
        """Zamanı ileri/geri sarar ve adım/olay indekslerini yeniden hizalar."""
        if not self.piece_data:
            return WaterfallActions()
        self.current_sec = max(0.0, min(self.total_sec, self.current_sec + float(delta_sec)))
        self.clear_waiting_state()

        steps = self.piece_data.get("steps", [])
        self.step_idx = 0
        for idx, step in enumerate(steps):
            if float(step["time"]) < self.current_sec - 0.02:
                self.step_idx = idx + 1
            else:
                break

        events = self.piece_data.get("events", [])
        self.triggered_event_indices = {
            idx for idx, ev in enumerate(events) if float(ev["time"]) < self.current_sec - 0.01
        }
        return WaterfallActions(clean_hanging_voices=True)

    def _tick_waiting_mode(
        self,
        dt: float,
        speed_ratio: float,
        cfg: WaterfallConfig,
        steps: List[dict],
        pedal_states: Dict[str, bool],
        actions: WaterfallActions,
    ) -> bool:
        """Beklemeli mod karesini işler; kullanıcı bekleniyorsa True (erken çıkış) döner."""
        if self.waiting_for_user:
            return True

        next_time = self.current_sec + dt * speed_ratio
        if self.step_idx < len(steps):
            target_step = steps[self.step_idx]
            st_time = float(target_step["time"])
            if next_time >= st_time:
                self.current_sec = st_time
                u_notes, auto_notes = split_step_by_hand_index(target_step, cfg.hand_idx)
                step_pedals_raw = target_step.get("pedals", {})
                step_pedal_vals = target_step.get("pedal_vals", {})

                if cfg.pedal_idx == 2:
                    actions.auto_pedal_triggers.append((step_pedals_raw, step_pedal_vals))
                    self.waiting_target_pedals = set()
                else:
                    self.waiting_target_pedals = set(step_pedals_raw.keys()) if cfg.pedal_idx == 1 else set()
                    actions.pedal_step_targets = set(step_pedals_raw.keys())

                if auto_notes:
                    actions.auto_hand_triggers.append(
                        (auto_notes, target_step.get("durs", {}), target_step.get("vels", {}), speed_ratio)
                    )

                if u_notes:
                    rem_notes = u_notes - self.satisfied_notes_in_step
                    pedal_ok = not self.waiting_target_pedals or all(
                        pedal_states.get(pk, False) for pk in self.waiting_target_pedals
                    )
                    if not rem_notes and pedal_ok:
                        self.step_idx += 1
                        self.clear_waiting_state()
                        actions.reset_tick_clock = True
                    else:
                        self.waiting_for_user = True
                        target_display = set(rem_notes if rem_notes else u_notes)
                        self.waiting_target_notes = target_display
                        f_map = target_step.get("fingers", {})
                        spn_s = " + ".join(
                            f"{midi_to_spn(n)}({f_map[n]})" if n in f_map else midi_to_spn(n)
                            for n in sorted(u_notes)
                        )
                        ped_hint = f" + 🦶 {', '.join(p.upper() for p in step_pedals_raw)}" if step_pedals_raw else ""
                        actions.status_text = t("wf_engine.expected", step=self.step_idx + 1, total=len(steps), notes=spn_s, pedal=ped_hint)
                        actions.mark_step_ready = True
                        actions.piano_highlights = {
                            "guide": set(),
                            "target": target_display,
                            "correct": set(self.satisfied_notes_in_step),
                            "wrong": set(),
                            "fingers": f_map,
                        }
                        return True
                else:
                    self.step_idx += 1
        self.current_sec = next_time
        return False

    def _tick_flowing_mode(
        self,
        dt: float,
        speed_ratio: float,
        cfg: WaterfallConfig,
        steps: List[dict],
        actions: WaterfallActions,
    ) -> None:
        self.current_sec += dt * speed_ratio
        while self.step_idx < len(steps) and float(steps[self.step_idx]["time"]) <= self.current_sec:
            st = steps[self.step_idx]
            step_pedals_raw = st.get("pedals", {})
            if cfg.pedal_idx == 2:
                actions.auto_pedal_triggers.append((step_pedals_raw, st.get("pedal_vals", {})))
            else:
                actions.pedal_step_targets = set(step_pedals_raw.keys())

            u_notes, auto_notes = split_step_by_hand_index(st, cfg.hand_idx)
            if auto_notes:
                actions.auto_hand_triggers.append(
                    (auto_notes, st.get("durs", {}), st.get("vels", {}), speed_ratio)
                )
            actions.piano_highlights = {
                "guide": set(),
                "target": u_notes,
                "correct": set(),
                "wrong": set(self.wrong_user_notes),
                "fingers": st.get("fingers", {}),
            }
            self.step_idx += 1

    def _tick_autoplay_mode(
        self,
        dt: float,
        speed_ratio: float,
        events: List[dict],
        actions: WaterfallActions,
    ) -> None:
        self.current_sec += dt * speed_ratio
        for idx_e, ev in enumerate(events):
            if idx_e in self.triggered_event_indices:
                continue
            if float(ev["time"]) <= self.current_sec:
                self.triggered_event_indices.add(idx_e)
                etype = ev.get("type")
                if etype == "note_on":
                    f_num = int(ev.get("finger", 0) or 0)
                    actions.sequencer_notes.append(
                        (int(ev["note"]), True, int(ev.get("vel", 85)), f_num if f_num else None)
                    )
                elif etype == "note_off":
                    actions.sequencer_notes.append((int(ev["note"]), False, 0, 0))
                elif etype == "cc":
                    actions.sequencer_ccs.append((int(ev["cc"]), int(ev["val"])))
            else:
                break

    def _apply_ab_loop_if_needed(
        self,
        cfg: WaterfallConfig,
        steps: List[dict],
        events: List[dict],
        actions: WaterfallActions,
    ) -> None:
        if not (cfg.loop.enabled and steps):
            return
        idx_a, idx_b, end_loop_sec = compute_loop_indices_and_end_sec(
            steps, cfg.loop.start_step, cfg.loop.end_step
        )
        if self.step_idx > idx_b or self.current_sec >= end_loop_sec:
            bumped = compute_speed_trainer_bump(
                cfg.loop.speed_up, cfg.tempo_pct, cfg.loop.target_tempo
            )
            effective_tempo = bumped if bumped is not None else cfg.tempo_pct
            if bumped is not None:
                actions.new_tempo_pct = bumped
            start_loop_sec = float(steps[idx_a]["time"])
            self.current_sec = start_loop_sec
            self.step_idx = idx_a
            self.clear_waiting_state()
            self.triggered_event_indices = {
                idx for idx, ev in enumerate(events) if float(ev["time"]) < start_loop_sec - 0.01
            }
            actions.clean_hanging_voices = True
            actions.status_text = (
                f"🔁 A-B Döngüsü (Adım {idx_a + 1} -> {idx_b + 1}) | Hız: %{effective_tempo}"
            )

    def tick(
        self,
        dt: float,
        cfg: WaterfallConfig,
        pedal_states: Dict[str, bool],
    ) -> WaterfallActions:
        """Bir zaman adımını ilerletir ve üretilen yan etkileri döner."""
        actions = WaterfallActions()
        if not self.is_running or self.is_paused or not self.piece_data:
            return actions

        safe_dt = min(0.08, max(0.0, float(dt)))
        speed_ratio = max(0.25, cfg.tempo_pct / 100.0)
        steps = self.piece_data.get("steps", [])
        events = self.piece_data.get("events", [])

        if cfg.mode_idx == 0:
            if self._tick_waiting_mode(safe_dt, speed_ratio, cfg, steps, pedal_states, actions):
                return actions
        elif cfg.mode_idx == 1:
            self._tick_flowing_mode(safe_dt, speed_ratio, cfg, steps, actions)
        else:
            self._tick_autoplay_mode(safe_dt, speed_ratio, events, actions)

        self._apply_ab_loop_if_needed(cfg, steps, events, actions)

        if self.current_sec >= self.total_sec:
            reset_actions = self.stop_and_reset()
            actions.clean_hanging_voices = True
            actions.clear_piano_highlights = reset_actions.clear_piano_highlights
            actions.completed_piece = True
        return actions

    def on_user_note_event(
        self,
        midi_note: int,
        pressed: bool,
        user_vel: int,
        cfg: WaterfallConfig,
        pedal_states: Dict[str, bool],
    ) -> WaterfallActions:
        """Kullanıcı nota basım/bırakımını değerlendirir ve yan etkileri döner."""
        actions = WaterfallActions()
        if not pressed:
            self.active_user_notes.discard(midi_note)
            self.wrong_user_notes.discard(midi_note)
            actions.piano_wrong_discard = midi_note
            return actions

        self.active_user_notes.add(midi_note)
        if not self.is_running or self.is_paused or not self.piece_data:
            return actions

        steps = self.piece_data.get("steps", [])
        tol_sec = max(0.02, float(cfg.tolerance_sec))

        if cfg.mode_idx == 0:
            curr_st = steps[self.step_idx] if (0 <= self.step_idx < len(steps)) else None
            if not curr_st:
                return actions
            u_notes, _ = split_step_by_hand_index(curr_st, cfg.hand_idx)
            f_map = curr_st.get("fingers", {})
            tgt_vel = int(curr_st.get("vels", {}).get(midi_note, 85))
            st_time = float(curr_st.get("time", 0.0))
            is_within_tol = self.waiting_for_user or (abs(st_time - self.current_sec) <= tol_sec)

            if is_within_tol and (midi_note in u_notes):
                dt_ms = (self.current_sec - st_time) * 1000.0 if not self.waiting_for_user else None
                self.wrong_user_notes.discard(midi_note)
                self.satisfied_notes_in_step.add(midi_note)
                rem = u_notes - self.satisfied_notes_in_step
                actions.piano_highlights = {
                    "guide": set(),
                    "target": rem,
                    "correct": set(self.satisfied_notes_in_step),
                    "wrong": set(),
                    "fingers": f_map,
                }
                actions.hit_record = make_hit_record(True, user_vel, tgt_vel, dt_ms, "✅")
                if not rem:
                    missing_pedals = [
                        pk for pk in self.waiting_target_pedals if not pedal_states.get(pk, False)
                    ]
                    if missing_pedals:
                        actions.status_text = t("wf_engine.need_pedal", pedals=", ".join(pk.upper() for pk in missing_pedals))
                    else:
                        self.clear_waiting_state()
                        self.step_idx += 1
                        actions.reset_tick_clock = True
            else:
                self.wrong_user_notes.add(midi_note)
                actions.piano_wrong_add = midi_note
                actions.hit_record = make_hit_record(False, user_vel, tgt_vel)
            return actions

        if cfg.mode_idx == 1:
            matched_step = None
            min_dt = float("inf")
            best_tgt_vel = 85
            for st in steps:
                st_t = float(st.get("time", 0.0))
                u_n, _ = split_step_by_hand_index(st, cfg.hand_idx)
                if midi_note in u_n:
                    n_dur = max(0.08, float(st.get("durs", {}).get(midi_note, 0.35)))
                    if (st_t - tol_sec) <= self.current_sec <= (st_t + n_dur + tol_sec):
                        dt_abs = abs(self.current_sec - st_t)
                        if dt_abs < min_dt:
                            min_dt = dt_abs
                            matched_step = st
                            best_tgt_vel = int(st.get("vels", {}).get(midi_note, 85))

            if matched_step is not None:
                dt_ms = (self.current_sec - float(matched_step.get("time", self.current_sec))) * 1000.0
                self.wrong_user_notes.discard(midi_note)
                actions.piano_wrong_discard = midi_note
                actions.piano_correct_add = midi_note
                actions.hit_record = make_hit_record(True, user_vel, best_tgt_vel, dt_ms, "🌊")
            else:
                self.wrong_user_notes.add(midi_note)
                actions.piano_wrong_add = midi_note
                actions.status_text = t("wf_engine.wrong_note", note=midi_to_spn(midi_note))
                actions.hit_record = make_hit_record(False, user_vel, 85)
        return actions

    def on_user_pedal_event(
        self,
        is_down: bool,
        cfg: WaterfallConfig,
        pedal_states: Dict[str, bool],
    ) -> WaterfallActions:
        """Beklemeli modda zorunlu pedal tamamlandığında adımı ilerletir."""
        actions = WaterfallActions()
        if not self.is_running or self.is_paused:
            return actions
        if is_down and cfg.mode_idx == 0 and self.waiting_for_user and self.waiting_target_pedals:
            rem = self.waiting_target_notes - self.satisfied_notes_in_step
            if not rem and all(pedal_states.get(pk, False) for pk in self.waiting_target_pedals):
                self.clear_waiting_state()
                self.step_idx += 1
                actions.reset_tick_clock = True
                actions.status_text = t("wf_engine.step_done")
        return actions
