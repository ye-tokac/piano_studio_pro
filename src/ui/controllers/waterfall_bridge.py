"""Şelale görünümünün (WaterfallView) ürettiği eylemleri ses/piyano/metrik katmanlarına uygulayan köprü."""

from typing import Any, Callable, Dict

from PyQt6.QtWidgets import QMessageBox, QWidget

from src.education.classical_engine import format_performance_report
from src.education.waterfall_types import WaterfallActions
from src.utils.i18n import t


class WaterfallActionBridge:
    """WaterfallView'den gelen WaterfallActions nesnelerini yan etkilere çevirir."""

    def __init__(
        self,
        parent: QWidget,
        input_ctrl: Any,
        edu_ctrl: Any,
        clear_focus_cb: Callable[[], None],
    ) -> None:
        self.parent = parent
        self.input_ctrl = input_ctrl
        self.edu_ctrl = edu_ctrl
        self._clear_focus_cb = clear_focus_cb

        self.waterfall_view: Any = None
        self.top_bar: Any = None
        self.piano_widget: Any = None

    def attach_views(self, *, waterfall_view: Any, top_bar: Any, piano_widget: Any) -> None:
        self.waterfall_view = waterfall_view
        self.top_bar = top_bar
        self.piano_widget = piano_widget

    def apply_waterfall_actions(self, actions: WaterfallActions) -> None:
        edu = self.edu_ctrl
        wf = self.waterfall_view
        pedal_states: Dict[str, bool] = self.input_ctrl.pedal_states

        for step_pedals_raw, step_pedal_vals in actions.auto_pedal_triggers:
            edu.trigger_auto_step_pedals(step_pedals_raw, step_pedal_vals)

        if actions.pedal_step_targets is not None and self.top_bar is not None:
            for pk, pw in self.top_bar.lbl_pedals.items():
                if pk in actions.pedal_step_targets:
                    pw.set_edu_visual(
                        target=True,
                        guide=False,
                        correct=pedal_states.get(pk, False),
                        wrong=False,
                        progress=0.0,
                        extra_text=t("library.press_pedal"),
                    )
                else:
                    pw.reset_edu()

        for auto_notes, durs, vels, spd in actions.auto_hand_triggers:
            edu.trigger_auto_hand_notes(auto_notes, durs, vels, spd)

        for note, pressed, vel, finger_hint in actions.sequencer_notes:
            if pressed and finger_hint:
                self.piano_widget.edu_finger_hints[note] = finger_hint
                self.piano_widget.request_redraw()
            elif not pressed:
                self.piano_widget.edu_finger_hints.pop(note, None)
                self.piano_widget.request_redraw()
            self.input_ctrl.trigger_note(note, pressed, vel, from_sequencer=True)

        for cc_num, cc_val in actions.sequencer_ccs:
            self.input_ctrl.on_sequencer_cc_event(cc_num, cc_val)

        if actions.mark_step_ready:
            edu.metrics_tracker.mark_step_ready()

        if actions.hit_record is not None:
            hr = actions.hit_record
            hit_fb = edu.metrics_tracker.record_hit(
                bool(hr["is_correct"]),
                int(hr["user_vel"]),
                int(hr["target_vel"]),
                timing_delta_ms=hr["timing_delta_ms"],
            )
            if hr["status_prefix"] and actions.status_text is None and wf is not None:
                wf.lbl_status.setText(f"{hr['status_prefix']} {hit_fb}")

        if actions.piano_highlights is not None:
            hl = actions.piano_highlights
            self.piano_widget.set_education_highlights(
                guide=hl["guide"],
                target=hl["target"],
                correct=hl["correct"],
                wrong=hl["wrong"],
                hold_progress={},
                fingers=hl["fingers"],
            )
        if actions.piano_wrong_add is not None:
            self.piano_widget.edu_wrong_notes.add(actions.piano_wrong_add)
            self.piano_widget.request_redraw()
        if actions.piano_wrong_discard is not None:
            self.piano_widget.edu_wrong_notes.discard(actions.piano_wrong_discard)
            self.piano_widget.request_redraw()
        if actions.piano_correct_add is not None:
            self.piano_widget.edu_correct_notes.add(actions.piano_correct_add)
            self.piano_widget.request_redraw()

        if actions.clean_hanging_voices:
            self.input_ctrl.clean_all_hanging_voices()
        if actions.clear_piano_highlights:
            self.piano_widget.clear_education_highlights()

    def on_waterfall_piece_completed(self) -> None:
        rep = self.edu_ctrl.metrics_tracker.build_summary_dict()
        if self.waterfall_view is not None:
            self.waterfall_view.lbl_status.setText(
                t("library.completed_wf", grade=rep["grade"], acc=rep["note_acc"])
            )

    def show_performance_report_dialog(self) -> None:
        rep = self.edu_ctrl.metrics_tracker.build_summary_dict()
        msg = format_performance_report(
            rep, self.edu_ctrl.edu_stats["streak"], self.edu_ctrl.edu_stats["completed"]
        )
        QMessageBox.information(self.parent, t("library.report_title"), msg)
        self._clear_focus_cb()
