"""Classic education, dynamic notation, A-B loop, and ear training view."""

from typing import Callable

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QComboBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QSpinBox,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from src.ui.views.ab_loop_panel import ABLoopPanelWidget
from src.ui.widgets.notation_widget import DynamicNotationWidget
from src.ui.widgets.overlays import DockableSlidePanel
from src.utils.edu_options import (
    EDU_CHORD_DIR_OPTIONS,
    EDU_HAND_OPTIONS,
    EDU_MODE_OPTIONS,
    EDU_PEDAL_OPTIONS,
    EDU_SCALE_DIR_OPTIONS,
    combo_canonical,
    populate_combo_options,
    populate_theory_combo,
    retranslate_combo_items,
    retranslate_theory_combo,
)
from src.utils.i18n import t
from src.utils.logger import logger
from src.utils.music_theory import NOTE_NAMES, SCALES_DICT


class EducationView(QWidget):
    """Left education control panel and right dynamic OSMD notation display."""

    mode_changed = pyqtSignal(str)
    load_piece_requested = pyqtSignal()
    load_recording_requested = pyqtSignal()
    library_piece_selected = pyqtSignal(int)
    refresh_library_requested = pyqtSignal()
    hand_changed = pyqtSignal(str)
    pedal_mode_changed = pyqtSignal(str)
    tempo_changed = pyqtSignal(int)
    scale_chord_param_changed = pyqtSignal()
    ab_profile_selected = pyqtSignal()
    ab_profile_save_requested = pyqtSignal()
    ab_profile_delete_requested = pyqtSignal()
    ab_controls_changed = pyqtSignal()
    edu_toggled = pyqtSignal(bool)
    preview_requested = pyqtSignal()
    pause_requested = pyqtSignal()
    reset_to_start_requested = pyqtSignal()
    ear_replay_requested = pyqtSignal()
    ear_hint_requested = pyqtSignal()
    report_requested = pyqtSignal()
    reset_stats_requested = pyqtSignal()
    splitter_moved = pyqtSignal()

    def __init__(
        self,
        current_step_provider: Callable[[], int] = lambda: 0,
        parent: QWidget = None,
    ) -> None:
        super().__init__(parent)
        self._current_step_provider = current_step_provider

        tab_layout = QVBoxLayout(self)
        tab_layout.setContentsMargins(4, 4, 4, 4)

        self.edu_splitter = QSplitter(Qt.Orientation.Horizontal)
        self.edu_splitter.setChildrenCollapsible(False)

        self.edu_left_panel = self._build_left_panel()
        right_widget = self._build_right_panel()

        self.edu_splitter.addWidget(self.edu_left_panel)
        self.edu_splitter.addWidget(right_widget)
        self.edu_splitter.setStretchFactor(0, 0)
        self.edu_splitter.setStretchFactor(1, 1)
        self.edu_splitter.setSizes([310, 1600])
        self.edu_splitter.splitterMoved.connect(lambda *_: self.splitter_moved.emit())

        tab_layout.addWidget(self.edu_splitter)
        self.dockable_edu_left = DockableSlidePanel(
            self.edu_left_panel,
            self.edu_splitter,
            "splitter",
            0,
            self,
            "left",
            self.btn_edu_panel_pin,
            initial_pinned=True,
            hide_pin_in_normal_mode=True,
        )
        self.retranslate_ui()

    def _build_left_panel(self) -> QWidget:
        panel = QWidget()
        panel.setMinimumWidth(280)
        panel.setMaximumWidth(325)
        left_col = QVBoxLayout(panel)
        left_col.setContentsMargins(2, 2, 2, 2)
        left_col.setSpacing(4)

        hl_edu_pin = QHBoxLayout()
        self.lbl_edu_head = QLabel()
        self.lbl_edu_head.setStyleSheet("color: #48cae4; font-weight: bold;")
        self.btn_edu_panel_pin = QPushButton()
        self.btn_edu_panel_pin.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_edu_panel_pin.setStyleSheet(
            "font-size: 11px; padding: 2px 8px; font-weight: bold; background-color: #0077b6; color: white;"
        )
        self.btn_edu_panel_pin.setVisible(False)
        hl_edu_pin.addWidget(self.lbl_edu_head)
        hl_edu_pin.addStretch()
        hl_edu_pin.addWidget(self.btn_edu_panel_pin)
        left_col.addLayout(hl_edu_pin)

        left_col.addWidget(self._build_config_group())
        left_col.addWidget(self._build_ab_group())
        left_col.addLayout(self._build_action_buttons_row1())
        left_col.addLayout(self._build_action_buttons_row2())
        left_col.addLayout(self._build_ear_buttons_row())
        left_col.addLayout(self._build_stats_row())
        left_col.addStretch()
        return panel

    def _build_config_group(self) -> QGroupBox:
        self.grp_edu_cfg = QGroupBox()
        fl_cfg = QFormLayout(self.grp_edu_cfg)
        fl_cfg.setContentsMargins(6, 4, 6, 4)
        fl_cfg.setVerticalSpacing(4)
        fl_cfg.setHorizontalSpacing(6)
        self.fl_edu_cfg = fl_cfg

        self.cmb_edu_mode = QComboBox()
        self.cmb_edu_mode.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        populate_combo_options(self.cmb_edu_mode, EDU_MODE_OPTIONS)
        self.cmb_edu_mode.currentIndexChanged.connect(lambda _: self.mode_changed.emit(combo_canonical(self.cmb_edu_mode)))
        fl_cfg.addRow("Mode:", self.cmb_edu_mode)

        self.w_edu_source = QWidget()
        vl_src = QVBoxLayout(self.w_edu_source)
        vl_src.setContentsMargins(0, 0, 0, 0)
        vl_src.setSpacing(3)
        hl_file = QHBoxLayout()
        self.btn_load_piece = QPushButton()
        self.btn_load_piece.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_load_piece.setStyleSheet("background-color: #2a9d8f; color: white; font-weight: bold;")
        self.btn_load_piece.clicked.connect(self.load_piece_requested.emit)
        self.btn_load_rec_piece = QPushButton()
        self.btn_load_rec_piece.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_load_rec_piece.clicked.connect(self.load_recording_requested.emit)
        hl_file.addWidget(self.btn_load_piece, 1)
        hl_file.addWidget(self.btn_load_rec_piece)
        vl_src.addLayout(hl_file)

        hl_lib = QHBoxLayout()
        self.cmb_edu_library = QComboBox()
        self.cmb_edu_library.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.cmb_edu_library.activated.connect(self.library_piece_selected.emit)
        btn_ref_lib = QPushButton("🔄")
        btn_ref_lib.setFixedWidth(28)
        btn_ref_lib.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        btn_ref_lib.clicked.connect(self.refresh_library_requested.emit)
        hl_lib.addWidget(self.cmb_edu_library, 1)
        hl_lib.addWidget(btn_ref_lib)
        vl_src.addLayout(hl_lib)
        fl_cfg.addRow("Source:", self.w_edu_source)

        self.cmb_edu_hand = QComboBox()
        self.cmb_edu_hand.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        populate_combo_options(self.cmb_edu_hand, EDU_HAND_OPTIONS)
        self.cmb_edu_hand.currentIndexChanged.connect(lambda _: self.hand_changed.emit(combo_canonical(self.cmb_edu_hand)))
        fl_cfg.addRow("Hand:", self.cmb_edu_hand)

        self.cmb_edu_pedal = QComboBox()
        self.cmb_edu_pedal.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        populate_combo_options(self.cmb_edu_pedal, EDU_PEDAL_OPTIONS)
        self.cmb_edu_pedal.currentIndexChanged.connect(
            lambda _: self.pedal_mode_changed.emit(combo_canonical(self.cmb_edu_pedal))
        )
        fl_cfg.addRow("Pedal:", self.cmb_edu_pedal)

        self.spn_edu_tempo_pct = QSpinBox()
        self.spn_edu_tempo_pct.setRange(25, 300)
        self.spn_edu_tempo_pct.setSingleStep(5)
        self.spn_edu_tempo_pct.setValue(100)
        self.spn_edu_tempo_pct.setSuffix(" %")
        self.spn_edu_tempo_pct.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        self.spn_edu_tempo_pct.valueChanged.connect(self.tempo_changed.emit)
        fl_cfg.addRow("Tempo:", self.spn_edu_tempo_pct)

        self.cmb_edu_root = QComboBox()
        self.cmb_edu_root.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.cmb_edu_root.addItems(NOTE_NAMES)
        self.cmb_edu_root.setCurrentText("C")
        self.cmb_edu_root.currentTextChanged.connect(lambda _: self.scale_chord_param_changed.emit())
        fl_cfg.addRow("Root Note:", self.cmb_edu_root)

        self.cmb_edu_type = QComboBox()
        self.cmb_edu_type.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        populate_theory_combo(self.cmb_edu_type, list(SCALES_DICT.keys()))
        self.cmb_edu_type.currentIndexChanged.connect(lambda _: self.scale_chord_param_changed.emit())
        fl_cfg.addRow("Scale/Chord:", self.cmb_edu_type)

        self.spn_edu_octave = QSpinBox()
        self.spn_edu_octave.setRange(1, 6)
        self.spn_edu_octave.setValue(4)
        self.spn_edu_octave.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        self.spn_edu_octave.valueChanged.connect(lambda _: self.scale_chord_param_changed.emit())
        fl_cfg.addRow("Octave:", self.spn_edu_octave)

        self.cmb_edu_dir = QComboBox()
        self.cmb_edu_dir.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        populate_combo_options(self.cmb_edu_dir, EDU_SCALE_DIR_OPTIONS)
        self.cmb_edu_dir.currentIndexChanged.connect(lambda _: self.scale_chord_param_changed.emit())
        fl_cfg.addRow("Direction / Inv.:", self.cmb_edu_dir)
        return self.grp_edu_cfg

    def _build_ab_group(self) -> QGroupBox:
        self.grp_ab = ABLoopPanelWidget(self._current_step_provider, self)
        self.cmb_edu_ab_profile = self.grp_ab.cmb_edu_ab_profile
        self.inp_edu_ab_prof_name = self.grp_ab.inp_edu_ab_prof_name
        self.chk_edu_ab_loop = self.grp_ab.chk_edu_ab_loop
        self.spn_edu_loop_a = self.grp_ab.spn_edu_loop_a
        self.spn_edu_loop_b = self.grp_ab.spn_edu_loop_b
        self.chk_edu_speed_trainer = self.grp_ab.chk_edu_speed_trainer
        self.spn_edu_target_tempo = self.grp_ab.spn_edu_target_tempo
        self.grp_ab.ab_profile_selected.connect(self.ab_profile_selected.emit)
        self.grp_ab.ab_profile_save_requested.connect(self.ab_profile_save_requested.emit)
        self.grp_ab.ab_profile_delete_requested.connect(self.ab_profile_delete_requested.emit)
        self.grp_ab.ab_controls_changed.connect(self.ab_controls_changed.emit)
        return self.grp_ab

    def _build_action_buttons_row1(self) -> QHBoxLayout:
        hl_btns1 = QHBoxLayout()
        self.btn_edu_toggle = QPushButton("🎓 Start Education")
        self.btn_edu_toggle.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_edu_toggle.setCheckable(True)
        self.btn_edu_toggle.setStyleSheet("font-weight: bold;")
        self.btn_edu_toggle.clicked.connect(self.edu_toggled.emit)
        hl_btns1.addWidget(self.btn_edu_toggle)

        self.btn_edu_preview = QPushButton("🔊 Preview")
        self.btn_edu_preview.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_edu_preview.setStyleSheet("background-color: #3a506b; color: white; font-weight: bold;")
        self.btn_edu_preview.clicked.connect(self.preview_requested.emit)
        hl_btns1.addWidget(self.btn_edu_preview)
        return hl_btns1

    def _build_action_buttons_row2(self) -> QHBoxLayout:
        hl_btns2 = QHBoxLayout()
        self.btn_edu_pause = QPushButton("⏸️ Pause")
        self.btn_edu_pause.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_edu_pause.setStyleSheet("background-color: #4a4e69; color: white; font-weight: bold;")
        self.btn_edu_pause.clicked.connect(self.pause_requested.emit)
        hl_btns2.addWidget(self.btn_edu_pause)

        self.btn_edu_next = QPushButton("⏭️ Rewind / Next")
        self.btn_edu_next.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_edu_next.clicked.connect(self.reset_to_start_requested.emit)
        hl_btns2.addWidget(self.btn_edu_next)
        return hl_btns2

    def _build_ear_buttons_row(self) -> QHBoxLayout:
        hl_ear_btns = QHBoxLayout()
        self.btn_ear_replay = QPushButton("🔁 Replay")
        self.btn_ear_replay.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_ear_replay.clicked.connect(self.ear_replay_requested.emit)
        hl_ear_btns.addWidget(self.btn_ear_replay)

        self.btn_ear_hint = QPushButton("💡 Hint")
        self.btn_ear_hint.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_ear_hint.clicked.connect(self.ear_hint_requested.emit)
        hl_ear_btns.addWidget(self.btn_ear_hint)

        self.btn_show_report = QPushButton()
        self.btn_show_report.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_show_report.setStyleSheet("background-color: #6d597a; color: white; font-weight: bold;")
        self.btn_show_report.clicked.connect(self.report_requested.emit)
        hl_ear_btns.addWidget(self.btn_show_report)
        return hl_ear_btns

    def _build_stats_row(self) -> QHBoxLayout:
        hl_stats = QHBoxLayout()
        self.lbl_edu_score = QLabel("✅ 0  |  ❌ 0  |  🔥 0")
        self.lbl_edu_score.setStyleSheet("font-weight: bold; color: #8ecae6;")
        hl_stats.addWidget(self.lbl_edu_score)
        self.btn_reset_score = QPushButton()
        self.btn_reset_score.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_reset_score.clicked.connect(self.reset_stats_requested.emit)
        hl_stats.addWidget(self.btn_reset_score)
        return hl_stats

    def _build_right_panel(self) -> QWidget:
        right_widget = QWidget()
        right_widget.setMinimumWidth(380)
        right_col = QVBoxLayout(right_widget)
        right_col.setContentsMargins(0, 0, 0, 0)
        right_col.setSpacing(0)

        self.lbl_midi_warning = QLabel("")
        self.lbl_midi_warning.setVisible(False)
        self.lbl_edu_title = QLabel("")
        self.lbl_edu_title.setVisible(False)
        self.lbl_edu_prompt = QLabel("")
        self.lbl_edu_prompt.setVisible(False)
        self.lbl_edu_notes_list = QLabel("")
        self.lbl_edu_notes_list.setVisible(False)

        top_info_bar = QHBoxLayout()
        top_info_bar.setContentsMargins(2, 0, 2, 2)
        self.pbar_edu_hold = QProgressBar()
        self.pbar_edu_hold.setRange(0, 100)
        self.pbar_edu_hold.setValue(0)
        self.pbar_edu_hold.setMaximumWidth(180)
        self.pbar_edu_hold.setMaximumHeight(12)
        self.pbar_edu_hold.setFormat("Hold: %p%")
        top_info_bar.addWidget(self.pbar_edu_hold)

        self.lbl_edu_metrics = QLabel("Speed: --- ms | Accuracy: --- | Scale: ---")
        self.lbl_edu_metrics.setStyleSheet("font-size: 10px; color: #8ecae6;")
        top_info_bar.addWidget(self.lbl_edu_metrics)
        top_info_bar.addStretch()
        right_col.addLayout(top_info_bar)

        self.notation_view = DynamicNotationWidget()
        right_col.addWidget(self.notation_view, 1)
        return right_widget

    def set_form_row_visible(self, field_widget: QWidget, visible: bool) -> None:
        """Show or hide a row in the education settings form along with its label."""
        if hasattr(self.fl_edu_cfg, "setRowVisible"):
            try:
                self.fl_edu_cfg.setRowVisible(field_widget, bool(visible))
                return
            except (TypeError, RuntimeError) as exc:
                logger.warn(f"Form row visibility fell back to manual toggle: {exc}")
        field_widget.setVisible(bool(visible))
        lbl = self.fl_edu_cfg.labelForField(field_widget)
        if lbl is not None:
            lbl.setVisible(bool(visible))

    def retranslate_ui(self) -> None:
        """Update classic education view headers, form labels, and button texts for the active language."""
        self.lbl_edu_head.setText(t("edu.header"))
        self.grp_edu_cfg.setTitle(t("edu.settings_group"))
        for field, key in (
            (self.cmb_edu_mode, "edu.mode"), (self.w_edu_source, "edu.source"),
            (self.cmb_edu_hand, "edu.hand"), (self.cmb_edu_pedal, "edu.pedal"),
            (self.spn_edu_tempo_pct, "edu.tempo"), (self.cmb_edu_root, "edu.root"),
            (self.cmb_edu_type, "edu.scale_chord"), (self.spn_edu_octave, "edu.octave"),
            (self.cmb_edu_dir, "edu.dir_inv"),
        ):
            if (lbl := self.fl_edu_cfg.labelForField(field)) is not None:
                lbl.setText(t(key))
        self.btn_load_piece.setText(t("edu.load_piece"))
        self.btn_load_rec_piece.setText(t("edu.selected_rec"))
        if not self.btn_edu_toggle.isChecked():
            self.btn_edu_toggle.setText(t("edu.start"))
        self.btn_edu_preview.setText(t("edu.preview"))
        self.btn_edu_pause.setText(t("edu.pause"))
        self.btn_edu_next.setText(t("edu.next_rewind"))
        self.btn_ear_replay.setText(t("edu.replay"))
        self.btn_ear_hint.setText(t("edu.hint"))
        self.btn_show_report.setText(t("edu.report"))
        self.btn_reset_score.setText(t("common.reset"))
        self.pbar_edu_hold.setFormat(t("edu.hold_format"))
        if "---" in self.lbl_edu_metrics.text():
            self.lbl_edu_metrics.setText(t("edu.metrics_empty"))
        retranslate_combo_items(self.cmb_edu_mode, EDU_MODE_OPTIONS)
        retranslate_combo_items(self.cmb_edu_hand, EDU_HAND_OPTIONS)
        retranslate_combo_items(self.cmb_edu_pedal, EDU_PEDAL_OPTIONS)
        retranslate_combo_items(self.cmb_edu_dir, EDU_SCALE_DIR_OPTIONS + EDU_CHORD_DIR_OPTIONS)
        retranslate_theory_combo(self.cmb_edu_type)
        self.grp_ab.retranslate_ui()
