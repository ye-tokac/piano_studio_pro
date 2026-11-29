"""Nota, pedal, PC klavye, donanım MIDI-In/Out ve asılı ses temizleme denetleyicisi."""

import time
from typing import Any, Callable, Dict, List, Optional, Set

from PyQt6.QtCore import QObject, pyqtSignal, pyqtSlot
from PyQt6.QtWidgets import QAbstractSpinBox, QApplication, QLineEdit, QTableWidget, QWidget

from src.midi.input_mapper import (
    apply_midi_velocity_offsets as _apply_midi_velocity_offsets,
    calculate_pc_velocity as _calculate_pc_velocity,
    resolve_key_to_midi_notes as _resolve_key_to_midi_notes,
)
from src.utils.i18n import t
from src.utils.music_theory import detect_live_chord, midi_to_spn


class InputController(QObject):
    """Tüm kullanıcı ve sequencer nota/pedal/MIDI giriş-çıkış akışını koordine eder."""

    midi_note_on_signal = pyqtSignal(int, int)
    midi_note_off_signal = pyqtSignal(int)
    midi_cc_signal = pyqtSignal(int, int)

    def __init__(
        self,
        window: QWidget,
        global_settings: Dict[str, Any],
        midi_io: Any,
        custom_driver: Any,
        save_settings_cb: Callable[[], None],
        clear_focus_cb: Callable[[], None],
        get_profile_data_cb: Callable[[], Dict[str, Any]],
        get_velocity_map_cb: Callable[[], Any],
        get_calibration_step_cb: Callable[[], Optional[str]],
        cancel_calibration_cb: Callable[[], bool],
        record_event_cb: Callable[[Dict[str, Any]], None],
        is_recording_cb: Callable[[], bool],
        get_record_start_time_cb: Callable[[], float],
        on_edu_note_cb: Callable[[int, bool, int], None],
        on_edu_pedal_cb: Callable[[str, bool, int], None],
        release_auto_hand_notes_cb: Callable[[], None],
    ) -> None:
        super().__init__(window)
        self.window = window
        self.global_settings = global_settings
        self.midi_io = midi_io
        self.custom_driver = custom_driver

        self._save_settings_cb = save_settings_cb
        self._clear_focus_cb = clear_focus_cb
        self._get_profile_data_cb = get_profile_data_cb
        self._get_velocity_map_cb = get_velocity_map_cb
        self._get_calibration_step_cb = get_calibration_step_cb
        self._cancel_calibration_cb = cancel_calibration_cb
        self._record_event_cb = record_event_cb
        self._is_recording_cb = is_recording_cb
        self._get_record_start_time_cb = get_record_start_time_cb
        self._on_edu_note_cb = on_edu_note_cb
        self._on_edu_pedal_cb = on_edu_pedal_cb
        self._release_auto_hand_notes_cb = release_auto_hand_notes_cb

        self.pressed_keys: Dict[str, List[int]] = {}
        self.physical_pedal_keys_down: Set[str] = set()
        self.active_modifiers: Dict[str, bool] = {"shift": False}
        self.pedal_states: Dict[str, bool] = {"sustain": False, "sostenuto": False, "soft": False}
        self.waiting_for_key_callback: Optional[Callable[[str], None]] = None
        self.active_capture_widgets: Set[Any] = set()
        self._last_lbl_note_t: float = 0.0

        self.top_bar: Any = None
        self.piano_widget: Any = None
        self.waterfall_view: Any = None
        self.profile_vel_view: Any = None
        self.base_kb_view: Any = None
        self.midi_calib_view: Any = None

        self.midi_note_on_signal.connect(self.on_midi_note_on)
        self.midi_note_off_signal.connect(self.on_midi_note_off)
        self.midi_cc_signal.connect(self.on_midi_cc)

    def attach_views(
        self,
        *,
        top_bar: Any,
        piano_widget: Any,
        waterfall_view: Any,
        profile_vel_view: Any,
        base_kb_view: Any,
        midi_calib_view: Any,
    ) -> None:
        self.top_bar = top_bar
        self.piano_widget = piano_widget
        self.waterfall_view = waterfall_view
        self.profile_vel_view = profile_vel_view
        self.base_kb_view = base_kb_view
        self.midi_calib_view = midi_calib_view

    def is_typing_mode(self) -> bool:
        fw = QApplication.focusWidget()
        return isinstance(fw, (QLineEdit, QAbstractSpinBox)) or bool(
            fw and fw.parent() and isinstance(fw.parent(), QTableWidget)
        )

    def is_inside_active_capture_widgets(self, widget: Optional[QWidget]) -> bool:
        curr = widget
        while curr is not None:
            if curr in self.active_capture_widgets:
                return True
            curr = curr.parentWidget() if hasattr(curr, "parentWidget") else None
        return False

    def cancel_active_listening_modes(self) -> bool:
        cancelled = False
        if self.waiting_for_key_callback is not None:
            self.waiting_for_key_callback = None
            cancelled = True
            press_txt = t("common.press_key")
            if self.profile_vel_view and self.profile_vel_view.btn_pick_custom_key.text() in ("Basın...", press_txt):
                self.profile_vel_view.btn_pick_custom_key.setText(t("profile_vel.pick_key"))
            if self.base_kb_view:
                if self.base_kb_view.btn_base_pick_key.text() in ("Basın...", press_txt):
                    self.base_kb_view.btn_base_pick_key.setText(t("base_kb.capture_key"))
                for p_key, (_, _, btn_key, _, _) in self.base_kb_view.pedal_ui_refs.items():
                    if btn_key.text() in ("Basın...", press_txt):
                        btn_key.setText(t("common.key_prefix", key=self.global_settings["pedals"][p_key]["key"]))
        if self._cancel_calibration_cb():
            cancelled = True
        self.active_capture_widgets.clear()
        return cancelled

    def send_raw_midi(self, msg: List[int]) -> None:
        self.midi_io.send_raw_midi(msg)

    def sync_pedals_to_active_engine(self) -> None:
        for p_type, is_on in self.pedal_states.items():
            cfg = self.global_settings["pedals"][p_type]
            val = cfg["val_on"] if is_on else cfg["val_off"]
            if self.custom_driver.active:
                self.custom_driver.set_cc(cfg["cc"], val)
            self.send_raw_midi([0xB0, cfg["cc"], val])

    def update_live_chord_display(self) -> None:
        if self.top_bar is not None and self.piano_widget is not None:
            chord_txt = detect_live_chord(self.piano_widget.active_notes.keys())
            self.top_bar.lbl_live_chord.setText(t("ctrl.live_chord", chord=chord_txt))

    def update_pedal_indicator_ui(self, p_type: str, active: bool, level: Optional[float] = None) -> None:
        if self.top_bar is None:
            return
        lbl = self.top_bar.lbl_pedals.get(p_type)
        if lbl is not None and hasattr(lbl, "set_pedal_state"):
            lbl.set_pedal_state(active, level)

    def trigger_note(
        self,
        midi_note: int,
        pressed: bool,
        custom_vel: Optional[int] = None,
        from_sequencer: bool = False,
    ) -> None:
        if pressed:
            vel = custom_vel if custom_vel is not None else _calculate_pc_velocity(self._get_profile_data_cb(), midi_note)
            if self.custom_driver.active:
                self.custom_driver.note_on(midi_note, vel)
            self.send_raw_midi([0x90, midi_note, vel])
            if self.piano_widget is not None:
                self.piano_widget.set_note_state(midi_note, vel, True)
            now_t = time.perf_counter()
            if self.top_bar is not None and (not from_sequencer or (now_t - self._last_lbl_note_t) > 0.06):
                self._last_lbl_note_t = now_t
                self.top_bar.lbl_last_note.setText(
                    t("ctrl.last_note", spn=midi_to_spn(midi_note), midi=midi_note, vel=vel)
                )
            if self._is_recording_cb() and not from_sequencer:
                self._record_event_cb(
                    {"time": now_t - self._get_record_start_time_cb(), "type": "note_on", "note": midi_note, "vel": vel}
                )
            self.update_live_chord_display()
            if not from_sequencer:
                self._on_edu_note_cb(midi_note, True, vel)
                if self.waterfall_view is not None:
                    self.waterfall_view.on_user_note_event(midi_note, True, user_vel=vel)
        else:
            if self.custom_driver.active:
                self.custom_driver.note_off(midi_note)
            self.send_raw_midi([0x80, midi_note, 0])
            if self.piano_widget is not None:
                self.piano_widget.set_note_state(midi_note, 0, False)
            self.update_live_chord_display()
            if self._is_recording_cb() and not from_sequencer:
                self._record_event_cb(
                    {"time": time.perf_counter() - self._get_record_start_time_cb(), "type": "note_off", "note": midi_note, "vel": 0}
                )
            if not from_sequencer:
                self._on_edu_note_cb(midi_note, False, 0)
                if self.waterfall_view is not None:
                    self.waterfall_view.on_user_note_event(midi_note, False, user_vel=0)

    def trigger_pedal(self, p_type: str, key_down: bool) -> None:
        cfg = self.global_settings["pedals"][p_type]
        if not cfg.get("active", True):
            return
        current_state = self.pedal_states[p_type]
        if cfg["mode"] == "hold":
            new_state = key_down
        elif cfg["mode"] == "toggle" and key_down:
            new_state = not current_state
        else:
            return
        if new_state != current_state:
            self.pedal_states[p_type] = new_state
            val = cfg["val_on"] if new_state else cfg["val_off"]
            cc = cfg["cc"]
            if self.custom_driver.active:
                self.custom_driver.set_cc(cc, val)
            self.send_raw_midi([0xB0, cc, val])
            self.update_pedal_indicator_ui(p_type, new_state, (val / 127.0) if new_state else 0.0)
            if self._is_recording_cb():
                self._record_event_cb(
                    {"time": time.perf_counter() - self._get_record_start_time_cb(), "type": "cc", "cc": cc, "val": val}
                )
            self._on_edu_pedal_cb(p_type, new_state, val)
            if self.waterfall_view is not None:
                self.waterfall_view.on_user_pedal_event(p_type, new_state)

    def on_sequencer_cc_event(self, cc: int, val: int) -> None:
        if self.custom_driver.active:
            self.custom_driver.set_cc(cc, val)
        self.send_raw_midi([0xB0, cc, val])
        for p_type, cfg in self.global_settings["pedals"].items():
            if cfg["cc"] == cc:
                is_on = val != cfg["val_off"] and val >= 6
                self.pedal_states[p_type] = is_on
                self.update_pedal_indicator_ui(p_type, is_on, (val / 127.0) if is_on else 0.0)

    def on_key_press(self, key_name: str) -> None:
        if not self.window.isActiveWindow():
            return
        if key_name == "shift":
            self.active_modifiers["shift"] = True
        if key_name == "esc":
            self.waiting_for_key_callback = None
            self._clear_focus_cb()
            return
        if self.waiting_for_key_callback is not None:
            cb = self.waiting_for_key_callback
            self.waiting_for_key_callback = None
            cb(key_name)
            return
        if key_name == "enter":
            self._clear_focus_cb()
        if self.is_typing_mode():
            return

        is_pedal = False
        for p_type, p_cfg in self.global_settings["pedals"].items():
            if key_name == p_cfg["key"]:
                self.physical_pedal_keys_down.add(p_type)
                self.trigger_pedal(p_type, True)
                is_pedal = True
        if is_pedal or not self.global_settings.get("pc_keyboard_active", True) or key_name in self.pressed_keys:
            return

        notes = _resolve_key_to_midi_notes(
            key_name,
            self._get_profile_data_cb(),
            self.global_settings.get("base_keymap", {}),
            shift_active=bool(self.active_modifiers.get("shift", False)),
        )
        if notes:
            self.pressed_keys[key_name] = notes
            for n in notes:
                self.trigger_note(n, True)

    def on_key_release(self, key_name: str) -> None:
        if key_name == "shift":
            self.active_modifiers["shift"] = False
        is_pedal = False
        for p_type, p_cfg in self.global_settings["pedals"].items():
            if key_name == p_cfg["key"]:
                self.physical_pedal_keys_down.discard(p_type)
                self.trigger_pedal(p_type, False)
                is_pedal = True
        if is_pedal or not self.global_settings.get("pc_keyboard_active", True):
            return
        if key_name in self.pressed_keys:
            notes = self.pressed_keys.pop(key_name)
            for n in notes:
                self.trigger_note(n, False)

    def refresh_midi_in_ports(self) -> None:
        if self.midi_calib_view is None:
            return
        cmb = self.midi_calib_view.cmb_midi_in
        cmb.blockSignals(True)
        cmb.clear()
        ports = self.midi_io.get_input_ports(callback=self.midi_in_callback)
        cmb.addItems(ports)
        saved = self.global_settings.get("midi_in_port_name", "Yok")
        if saved in ports:
            cmb.setCurrentText(saved)
        cmb.blockSignals(False)

    def select_midi_in_port(self, port_name: str) -> None:
        self.global_settings["midi_in_port_name"] = port_name
        self._save_settings_cb()
        self.midi_io.select_input_port(port_name)
        self._clear_focus_cb()

    def midi_in_callback(self, event: Any, _data: Any = None) -> None:
        msg, _dt = event
        if len(msg) >= 3:
            status = msg[0] & 0xF0
            if status == 0x90 and msg[2] > 0:
                self.midi_note_on_signal.emit(msg[1], msg[2])
            elif status == 0x80 or (status == 0x90 and msg[2] == 0):
                self.midi_note_off_signal.emit(msg[1])
            elif status == 0xB0:
                self.midi_cc_signal.emit(msg[1], msg[2])

    @pyqtSlot(int, int)
    def on_midi_cc(self, cc: int, val: int) -> None:
        if self.custom_driver.active:
            self.custom_driver.set_cc(cc, val)
        self.send_raw_midi([0xB0, cc, val])
        if self._is_recording_cb():
            self._record_event_cb(
                {"time": time.perf_counter() - self._get_record_start_time_cb(), "type": "cc", "cc": cc, "val": val}
            )
        for p_type, cfg in self.global_settings["pedals"].items():
            if cfg["cc"] == cc:
                is_on = val >= 6
                self.pedal_states[p_type] = is_on
                self.update_pedal_indicator_ui(p_type, is_on, val / 127.0)
                self._on_edu_pedal_cb(p_type, is_on, val)
                if self.waterfall_view is not None:
                    self.waterfall_view.on_user_pedal_event(p_type, is_on)

    @pyqtSlot(int, int)
    def on_midi_note_on(self, note: int, velocity: int) -> None:
        v_map = self._get_velocity_map_cb()
        calibrated_vel = int(v_map[velocity])
        if self.midi_calib_view is not None:
            self.midi_calib_view.calib_graph.set_last_hit(velocity, calibrated_vel)
        calib_step = self._get_calibration_step_cb()
        if calib_step and self.midi_calib_view is not None:
            self.midi_calib_view.calibration_rows[calib_step]["current_val"] = velocity
            self.midi_calib_view.calibration_rows[calib_step]["val_lbl"].setText(str(velocity))
        else:
            final_vel = _apply_midi_velocity_offsets(self._get_profile_data_cb(), note, calibrated_vel)
            self.trigger_note(note, True, custom_vel=final_vel)

    @pyqtSlot(int)
    def on_midi_note_off(self, note: int) -> None:
        if not self._get_calibration_step_cb():
            self.trigger_note(note, False)

    def clean_all_hanging_voices(self) -> None:
        self._release_auto_hand_notes_cb()
        if self.piano_widget is not None:
            self.piano_widget.active_notes.clear()
            self.piano_widget.edu_finger_hints.clear()
            self.piano_widget.request_redraw()
        self.custom_driver.panic_all_notes_off()
        self.send_raw_midi([0xB0, 123, 0])
        self.send_raw_midi([0xB0, 120, 0])
        for p_type, cfg in self.global_settings["pedals"].items():
            if cfg["mode"] == "hold" and p_type not in self.physical_pedal_keys_down:
                self.pedal_states[p_type] = False
                if self.custom_driver.active:
                    self.custom_driver.set_cc(cfg["cc"], cfg["val_off"])
                self.send_raw_midi([0xB0, cfg["cc"], cfg["val_off"]])
                self.update_pedal_indicator_ui(p_type, False, 0.0)
            else:
                is_on = self.pedal_states[p_type]
                val = cfg["val_on"] if is_on else cfg["val_off"]
                if self.custom_driver.active:
                    self.custom_driver.set_cc(cfg["cc"], val)
                self.send_raw_midi([0xB0, cfg["cc"], val])
                self.update_pedal_indicator_ui(p_type, is_on, (val / 127.0) if is_on else 0.0)
        self.update_live_chord_display()
