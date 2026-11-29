"""Performans, metronom ve SMF kayıt/çalma görünümü."""

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QComboBox,
    QFormLayout,
    QFrame,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QSplitter,
    QVBoxLayout,
    QWidget,
)


from src.utils.i18n import t


class PerformanceView(QWidget):
    """Serbest çalım parametreleri, dahili metronom ve SMF kayıt kütüphanesi görünümü."""

    profile_params_changed = pyqtSignal()
    bpm_changed = pyqtSignal(int)
    signature_changed = pyqtSignal(str)
    metronome_toggled = pyqtSignal(bool)
    recording_toggled = pyqtSignal(bool)
    open_external_file_requested = pyqtSignal()
    recording_selection_changed = pyqtSignal()
    play_requested = pyqtSignal()
    pause_requested = pyqtSignal()
    stop_requested = pyqtSignal()
    tempo_pct_changed = pyqtSignal(int)
    rename_recording_requested = pyqtSignal()
    delete_recording_requested = pyqtSignal()
    export_wav_smart_requested = pyqtSignal()
    export_wav_live_requested = pyqtSignal()

    def __init__(self, parent: QWidget = None) -> None:
        super().__init__(parent)
        tab_layout = QVBoxLayout(self)
        tab_layout.setContentsMargins(4, 4, 4, 4)

        perf_splitter = QSplitter(Qt.Orientation.Horizontal)
        perf_splitter.setChildrenCollapsible(False)

        left_scroll = QScrollArea()
        left_scroll.setWidgetResizable(True)
        left_scroll.setFrameShape(QFrame.Shape.NoFrame)
        left_scroll.setMinimumWidth(240)
        left_scroll.setMaximumWidth(520)
        left_widget = QWidget()
        left_col = QVBoxLayout(left_widget)
        left_col.setContentsMargins(0, 0, 4, 0)

        self.grp_play = QGroupBox()
        fl_play = QFormLayout(self.grp_play)

        self.spn_octave = QSpinBox()
        self.spn_octave.setRange(0, 8)
        self.spn_octave.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        self.spn_octave.valueChanged.connect(lambda _: self.profile_params_changed.emit())
        self.lbl_octave = QLabel()
        fl_play.addRow(self.lbl_octave, self.spn_octave)

        self.spn_transpose = QSpinBox()
        self.spn_transpose.setRange(-24, 24)
        self.spn_transpose.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        self.spn_transpose.valueChanged.connect(lambda _: self.profile_params_changed.emit())
        self.lbl_transpose = QLabel()
        fl_play.addRow(self.lbl_transpose, self.spn_transpose)

        self.spn_def_vel = QSpinBox()
        self.spn_def_vel.setRange(1, 127)
        self.spn_def_vel.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        self.spn_def_vel.valueChanged.connect(lambda _: self.profile_params_changed.emit())
        self.lbl_def_vel = QLabel()
        fl_play.addRow(self.lbl_def_vel, self.spn_def_vel)

        self.spn_humanize = QSpinBox()
        self.spn_humanize.setRange(0, 35)
        self.spn_humanize.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        self.spn_humanize.valueChanged.connect(lambda _: self.profile_params_changed.emit())
        self.lbl_humanize = QLabel()
        fl_play.addRow(self.lbl_humanize, self.spn_humanize)
        left_col.addWidget(self.grp_play)

        self.grp_metro = QGroupBox()
        fl_metro = QFormLayout(self.grp_metro)
        self.spn_bpm = QSpinBox()
        self.spn_bpm.setRange(30, 300)
        self.spn_bpm.setValue(120)
        self.spn_bpm.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        self.spn_bpm.valueChanged.connect(self.bpm_changed.emit)
        self.lbl_bpm = QLabel()
        fl_metro.addRow(self.lbl_bpm, self.spn_bpm)

        self.cmb_signature = QComboBox()
        self.cmb_signature.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.cmb_signature.addItems(["4/4", "3/4", "2/4", "6/8", "5/4", "7/8"])
        self.cmb_signature.currentTextChanged.connect(self.signature_changed.emit)
        self.lbl_signature = QLabel()
        fl_metro.addRow(self.lbl_signature, self.cmb_signature)

        self.btn_metro_toggle = QPushButton()
        self.btn_metro_toggle.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_metro_toggle.setCheckable(True)
        self.btn_metro_toggle.clicked.connect(self.metronome_toggled.emit)
        fl_metro.addRow(self.btn_metro_toggle)

        self.lbl_metro_beat = QLabel()
        self.lbl_metro_beat.setStyleSheet("font-weight: bold; color: #06d6a0;")
        fl_metro.addRow(self.lbl_metro_beat)
        left_col.addWidget(self.grp_metro)
        left_col.addStretch()
        left_scroll.setWidget(left_widget)

        self.grp_rec = QGroupBox()
        self.grp_rec.setMinimumWidth(340)
        vl_rec = QVBoxLayout(self.grp_rec)
        hl_rec_top = QHBoxLayout()
        self.inp_rec_name = QLineEdit()
        self.inp_rec_name.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        hl_rec_top.addWidget(self.inp_rec_name, 1)

        self.btn_rec = QPushButton()
        self.btn_rec.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_rec.setCheckable(True)
        self.btn_rec.clicked.connect(self.recording_toggled.emit)
        hl_rec_top.addWidget(self.btn_rec)

        self.btn_open_ext = QPushButton()
        self.btn_open_ext.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_open_ext.clicked.connect(self.open_external_file_requested.emit)
        hl_rec_top.addWidget(self.btn_open_ext)
        vl_rec.addLayout(hl_rec_top)

        self.lst_recordings = QListWidget()
        self.lst_recordings.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.lst_recordings.itemSelectionChanged.connect(self.recording_selection_changed.emit)
        vl_rec.addWidget(self.lst_recordings, 1)

        hl_list_actions = QHBoxLayout()
        self.btn_play = QPushButton()
        self.btn_play.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_play.clicked.connect(self.play_requested.emit)
        hl_list_actions.addWidget(self.btn_play)

        self.btn_pause_perf = QPushButton()
        self.btn_pause_perf.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_pause_perf.clicked.connect(self.pause_requested.emit)
        hl_list_actions.addWidget(self.btn_pause_perf)

        self.btn_stop = QPushButton()
        self.btn_stop.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_stop.clicked.connect(self.stop_requested.emit)
        hl_list_actions.addWidget(self.btn_stop)

        self.lbl_speed = QLabel()
        hl_list_actions.addWidget(self.lbl_speed)
        self.spn_perf_tempo_pct = QSpinBox()
        self.spn_perf_tempo_pct.setRange(25, 300)
        self.spn_perf_tempo_pct.setSingleStep(5)
        self.spn_perf_tempo_pct.setValue(100)
        self.spn_perf_tempo_pct.setSuffix(" %")
        self.spn_perf_tempo_pct.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        self.spn_perf_tempo_pct.valueChanged.connect(self.tempo_pct_changed.emit)
        hl_list_actions.addWidget(self.spn_perf_tempo_pct)

        self.btn_rename_rec = QPushButton()
        self.btn_rename_rec.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_rename_rec.clicked.connect(self.rename_recording_requested.emit)
        hl_list_actions.addWidget(self.btn_rename_rec)

        self.btn_del_rec = QPushButton()
        self.btn_del_rec.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_del_rec.setStyleSheet("background-color: #780000; color: white;")
        self.btn_del_rec.clicked.connect(self.delete_recording_requested.emit)
        hl_list_actions.addWidget(self.btn_del_rec)
        vl_rec.addLayout(hl_list_actions)

        self.lbl_rec_status = QLabel()
        self.lbl_rec_status.setStyleSheet("color: #8ecae6; font-weight: bold;")
        vl_rec.addWidget(self.lbl_rec_status)

        hl_exports = QHBoxLayout()
        self.btn_export_smart = QPushButton()
        self.btn_export_smart.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_export_smart.setStyleSheet("background-color: #2a9d8f; color: white; font-weight: bold;")
        self.btn_export_smart.clicked.connect(self.export_wav_smart_requested.emit)
        hl_exports.addWidget(self.btn_export_smart)

        self.btn_export_live = QPushButton()
        self.btn_export_live.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_export_live.clicked.connect(self.export_wav_live_requested.emit)
        hl_exports.addWidget(self.btn_export_live)
        vl_rec.addLayout(hl_exports)

        perf_splitter.addWidget(left_scroll)
        perf_splitter.addWidget(self.grp_rec)
        perf_splitter.setStretchFactor(0, 1)
        perf_splitter.setStretchFactor(1, 2)
        perf_splitter.setSizes([340, 720])
        tab_layout.addWidget(perf_splitter)
        self.retranslate_ui()

    def retranslate_ui(self) -> None:
        """Performans görünümü metinlerini aktif dile göre günceller."""
        self.grp_play.setTitle(t("perf.play_group"))
        self.lbl_octave.setText(t("perf.octave"))
        self.lbl_transpose.setText(t("perf.transpose"))
        self.lbl_def_vel.setText(t("perf.default_vel"))
        self.lbl_humanize.setText(t("perf.humanize"))
        self.grp_metro.setTitle(t("perf.metro_group"))
        self.lbl_bpm.setText(t("perf.bpm"))
        self.lbl_signature.setText(t("perf.signature"))
        if not self.btn_metro_toggle.isChecked():
            self.btn_metro_toggle.setText(t("perf.metro_start"))
        if "-" in self.lbl_metro_beat.text() or not self.lbl_metro_beat.text():
            self.lbl_metro_beat.setText(t("perf.beat_empty"))
        self.grp_rec.setTitle(t("perf.rec_group"))
        self.inp_rec_name.setPlaceholderText(t("perf.rec_name_placeholder"))
        if not self.btn_rec.isChecked():
            self.btn_rec.setText(t("perf.new_rec"))
        self.btn_open_ext.setText(t("perf.open_file"))
        self.btn_play.setText(t("perf.play"))
        self.btn_pause_perf.setText(t("perf.pause"))
        self.btn_stop.setText(t("perf.stop"))
        self.lbl_speed.setText(t("perf.speed"))
        self.btn_rename_rec.setText(t("perf.rename"))
        self.btn_del_rec.setText(t("common.delete_icon"))
        if not self.lbl_rec_status.text() or self.lbl_rec_status.text() in ("Hazır.", "Ready."):
            self.lbl_rec_status.setText(t("common.ready"))
        self.btn_export_smart.setText(t("perf.export_wav"))
        self.btn_export_live.setText(t("perf.export_live"))
