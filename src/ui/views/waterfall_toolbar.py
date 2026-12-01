"""Top toolbar, A-B loop bar, and timeline progress bar for the Waterfall view."""

from typing import Callable

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QProgressBar,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)


from src.utils.i18n import t


class WaterfallToolbarWidget(QWidget):
    """Waterfall flow mode top control bar (load piece, mode/hand/pedal, A-B loop, progress)."""

    load_piece_requested = pyqtSignal()
    library_piece_selected = pyqtSignal(int)
    load_recording_requested = pyqtSignal()
    start_pause_requested = pyqtSignal()
    stop_reset_requested = pyqtSignal()
    mode_or_hand_changed = pyqtSignal(int)
    lookahead_changed = pyqtSignal(int)
    tempo_changed = pyqtSignal(int)
    report_requested = pyqtSignal()
    piano_toggle_requested = pyqtSignal()
    fullscreen_toggle_requested = pyqtSignal()
    ab_controls_changed = pyqtSignal()
    ab_profile_selected = pyqtSignal()
    ab_profile_save_requested = pyqtSignal()
    ab_profile_delete_requested = pyqtSignal()

    def __init__(self, current_step_provider: Callable[[], int], parent: QWidget = None) -> None:
        super().__init__(parent)
        self._current_step_provider = current_step_provider
        self.setObjectName("wfControlsWidget")
        self.setStyleSheet(
            "#wfControlsWidget { background-color: #1a1a24; border-bottom: 2px solid #3a3a4c; border-radius: 4px; padding: 2px; }"
        )
        controls_vl = QVBoxLayout(self)
        controls_vl.setContentsMargins(4, 2, 4, 2)
        controls_vl.setSpacing(3)
        controls_vl.addLayout(self._build_top_bar())
        controls_vl.addLayout(self._build_loop_bar())
        controls_vl.addLayout(self._build_info_bar())
        self.retranslate_ui()

    def _build_top_bar(self) -> QHBoxLayout:
        top_bar = QHBoxLayout()
        top_bar.setSpacing(5)

        self.btn_load = QPushButton()
        self.btn_load.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_load.setStyleSheet("background-color: #2a9d8f; color: white; font-weight: bold;")
        self.btn_load.clicked.connect(self.load_piece_requested.emit)
        top_bar.addWidget(self.btn_load)

        self.cmb_wf_library = QComboBox()
        self.cmb_wf_library.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.cmb_wf_library.setMinimumWidth(120)
        self.cmb_wf_library.activated.connect(self.library_piece_selected.emit)
        top_bar.addWidget(self.cmb_wf_library)

        self.btn_rec = QPushButton()
        self.btn_rec.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_rec.clicked.connect(self.load_recording_requested.emit)
        top_bar.addWidget(self.btn_rec)

        self.btn_start_pause = QPushButton()
        self.btn_start_pause.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_start_pause.setStyleSheet("background-color: #0078d7; color: white; font-weight: bold;")
        self.btn_start_pause.clicked.connect(self.start_pause_requested.emit)
        top_bar.addWidget(self.btn_start_pause)

        self.btn_stop = QPushButton()
        self.btn_stop.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_stop.clicked.connect(self.stop_reset_requested.emit)
        top_bar.addWidget(self.btn_stop)

        self.lbl_mode = QLabel()
        top_bar.addWidget(self.lbl_mode)
        self.cmb_mode = QComboBox()
        self.cmb_mode.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.cmb_mode.addItems(["", "", ""])
        self.cmb_mode.currentIndexChanged.connect(self.mode_or_hand_changed.emit)
        top_bar.addWidget(self.cmb_mode)

        self.lbl_hand = QLabel()
        top_bar.addWidget(self.lbl_hand)
        self.cmb_hand = QComboBox()
        self.cmb_hand.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.cmb_hand.addItems(["", "", ""])
        self.cmb_hand.currentIndexChanged.connect(self.mode_or_hand_changed.emit)
        top_bar.addWidget(self.cmb_hand)

        self.lbl_pedal = QLabel()
        top_bar.addWidget(self.lbl_pedal)
        self.cmb_pedal = QComboBox()
        self.cmb_pedal.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.cmb_pedal.addItems(["", "", ""])
        self.cmb_pedal.currentIndexChanged.connect(self.mode_or_hand_changed.emit)
        top_bar.addWidget(self.cmb_pedal)

        self.lbl_view = QLabel()
        top_bar.addWidget(self.lbl_view)
        self.spn_lookahead = QSpinBox()
        self.spn_lookahead.setRange(1000, 6000)
        self.spn_lookahead.setSingleStep(250)
        self.spn_lookahead.setValue(2800)
        self.spn_lookahead.setSuffix(" ms")
        self.spn_lookahead.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        self.spn_lookahead.valueChanged.connect(self.lookahead_changed.emit)
        top_bar.addWidget(self.spn_lookahead)

        self.lbl_speed = QLabel()
        top_bar.addWidget(self.lbl_speed)
        self.spn_tempo = QSpinBox()
        self.spn_tempo.setRange(25, 300)
        self.spn_tempo.setSingleStep(5)
        self.spn_tempo.setValue(100)
        self.spn_tempo.setSuffix(" %")
        self.spn_tempo.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        self.spn_tempo.valueChanged.connect(self.tempo_changed.emit)
        top_bar.addWidget(self.spn_tempo)

        self.btn_wf_report = QPushButton()
        self.btn_wf_report.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_wf_report.setStyleSheet("background-color: #6d597a; color: white; font-weight: bold;")
        self.btn_wf_report.clicked.connect(self.report_requested.emit)
        top_bar.addWidget(self.btn_wf_report)

        self.btn_pin = QPushButton()
        self.btn_pin.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_pin.setStyleSheet("font-size: 11px; padding: 3px 8px; font-weight: bold; background-color: #0077b6; color: white;")
        self.btn_pin.setVisible(False)
        top_bar.addWidget(self.btn_pin)

        self.btn_wf_piano = QPushButton()
        self.btn_wf_piano.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_wf_piano.setVisible(False)
        self.btn_wf_piano.clicked.connect(self.piano_toggle_requested.emit)
        top_bar.addWidget(self.btn_wf_piano)

        self.btn_wf_fs = QPushButton()
        self.btn_wf_fs.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_wf_fs.clicked.connect(self.fullscreen_toggle_requested.emit)
        top_bar.addWidget(self.btn_wf_fs)
        return top_bar

    def _build_loop_bar(self) -> QHBoxLayout:
        loop_bar = QHBoxLayout()
        loop_bar.setSpacing(5)
        self.chk_wf_loop = QCheckBox()
        self.chk_wf_loop.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.chk_wf_loop.toggled.connect(lambda _: self.ab_controls_changed.emit())
        loop_bar.addWidget(self.chk_wf_loop)

        loop_bar.addWidget(QLabel("A:"))
        self.spn_wf_loop_a = QSpinBox()
        self.spn_wf_loop_a.setRange(1, 9999)
        self.spn_wf_loop_a.setValue(1)
        self.spn_wf_loop_a.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        self.spn_wf_loop_a.valueChanged.connect(lambda _: self.ab_controls_changed.emit())
        loop_bar.addWidget(self.spn_wf_loop_a)

        self.btn_wf_set_a = QPushButton()
        self.btn_wf_set_a.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_wf_set_a.clicked.connect(lambda: self.spn_wf_loop_a.setValue(max(1, self._current_step_provider() + 1)))
        loop_bar.addWidget(self.btn_wf_set_a)

        loop_bar.addWidget(QLabel("B:"))
        self.spn_wf_loop_b = QSpinBox()
        self.spn_wf_loop_b.setRange(2, 9999)
        self.spn_wf_loop_b.setValue(16)
        self.spn_wf_loop_b.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        self.spn_wf_loop_b.valueChanged.connect(lambda _: self.ab_controls_changed.emit())
        loop_bar.addWidget(self.spn_wf_loop_b)

        self.btn_wf_set_b = QPushButton()
        self.btn_wf_set_b.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_wf_set_b.clicked.connect(
            lambda: self.spn_wf_loop_b.setValue(max(self.spn_wf_loop_a.value() + 1, self._current_step_provider() + 1))
        )
        loop_bar.addWidget(self.btn_wf_set_b)

        self.chk_wf_speed_up = QCheckBox()
        self.chk_wf_speed_up.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.chk_wf_speed_up.toggled.connect(lambda _: self.ab_controls_changed.emit())
        loop_bar.addWidget(self.chk_wf_speed_up)

        self.lbl_target = QLabel()
        loop_bar.addWidget(self.lbl_target)
        self.spn_wf_target_tempo = QSpinBox()
        self.spn_wf_target_tempo.setRange(50, 250)
        self.spn_wf_target_tempo.setSingleStep(5)
        self.spn_wf_target_tempo.setValue(100)
        self.spn_wf_target_tempo.setSuffix(" %")
        self.spn_wf_target_tempo.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        self.spn_wf_target_tempo.valueChanged.connect(lambda _: self.ab_controls_changed.emit())
        loop_bar.addWidget(self.spn_wf_target_tempo)

        self.lbl_loop_profile = QLabel()
        loop_bar.addWidget(self.lbl_loop_profile)
        self.cmb_wf_ab_profile = QComboBox()
        self.cmb_wf_ab_profile.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.cmb_wf_ab_profile.setMinimumWidth(110)
        self.cmb_wf_ab_profile.activated.connect(lambda _: self.ab_profile_selected.emit())
        loop_bar.addWidget(self.cmb_wf_ab_profile)

        self.inp_wf_ab_prof_name = QLineEdit()
        self.inp_wf_ab_prof_name.setMaximumWidth(95)
        self.inp_wf_ab_prof_name.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        loop_bar.addWidget(self.inp_wf_ab_prof_name)

        self.btn_wf_save_ab = QPushButton("💾")
        self.btn_wf_save_ab.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_wf_save_ab.clicked.connect(self.ab_profile_save_requested.emit)
        loop_bar.addWidget(self.btn_wf_save_ab)

        self.btn_wf_del_ab = QPushButton("🗑️")
        self.btn_wf_del_ab.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_wf_del_ab.clicked.connect(self.ab_profile_delete_requested.emit)
        loop_bar.addWidget(self.btn_wf_del_ab)

        loop_bar.addStretch()
        return loop_bar

    def _build_info_bar(self) -> QHBoxLayout:
        info_bar = QHBoxLayout()
        self.lbl_status = QLabel()
        self.lbl_status.setStyleSheet("color: #ffd166; font-weight: bold;")
        info_bar.addWidget(self.lbl_status, 1)

        self.pbar_timeline = QProgressBar()
        self.pbar_timeline.setRange(0, 1000)
        self.pbar_timeline.setValue(0)
        self.pbar_timeline.setMaximumWidth(280)
        self.pbar_timeline.setStyleSheet(
            "QProgressBar { border: 1px solid #454555; border-radius: 4px; background-color: #15151a; "
            "text-align: center; color: #ffffff; font-weight: bold; min-height: 18px; } "
            "QProgressBar::chunk { background-color: #00b4d8; border-radius: 3px; }"
        )
        info_bar.addWidget(self.pbar_timeline)
        return info_bar

    def retranslate_ui(self) -> None:
        """Update all texts and tooltips in the waterfall toolbar for the active language."""
        self.btn_load.setText(t("waterfall.load_piece"))
        self.cmb_wf_library.setToolTip(t("waterfall.library_tooltip"))
        self.btn_rec.setText(t("waterfall.selected_rec"))
        if not self.btn_start_pause.text() or self.btn_start_pause.text() in ("▶ Başlat", "▶ Start"):
            self.btn_start_pause.setText(t("waterfall.start"))
        self.btn_stop.setText(t("waterfall.rewind"))
        self.lbl_mode.setText(t("waterfall.mode"))
        for i in range(3):
            self.cmb_mode.setItemText(i, t(f"waterfall.mode_{i}"))
            self.cmb_hand.setItemText(i, t(f"waterfall.hand_{i}"))
            self.cmb_pedal.setItemText(i, t(f"waterfall.pedal_{i}"))
        self.lbl_hand.setText(t("waterfall.hand"))
        self.lbl_pedal.setText(t("waterfall.pedal"))
        self.lbl_view.setText(t("waterfall.view"))
        self.lbl_speed.setText(t("waterfall.speed"))
        self.btn_wf_report.setText(t("waterfall.report"))
        self.btn_pin.setText(t("common.pin"))
        self.btn_wf_piano.setText(t("common.hide_keyboard"))
        self.btn_wf_fs.setText(t("common.fullscreen"))
        self.chk_wf_loop.setText(t("waterfall.ab_loop"))
        self.btn_wf_set_a.setText(t("waterfall.set_a"))
        self.btn_wf_set_b.setText(t("waterfall.set_b"))
        self.chk_wf_speed_up.setText(t("waterfall.speed_up"))
        self.lbl_target.setText(t("waterfall.target"))
        self.lbl_loop_profile.setText(t("waterfall.loop_profile"))
        self.inp_wf_ab_prof_name.setPlaceholderText(t("waterfall.section_placeholder"))
        self.btn_wf_save_ab.setToolTip(t("waterfall.save_ab_tooltip"))
        self.btn_wf_del_ab.setToolTip(t("waterfall.del_ab_tooltip"))
        if not self.lbl_status.text() or self.lbl_status.text().startswith("🎼"):
            self.lbl_status.setText(t("waterfall.waiting_piece"))
        if self.pbar_timeline.value() == 0:
            self.pbar_timeline.setFormat(t("waterfall.timeline_empty"))
