"""Donanım MIDI girişi, 5 kademeli kalibrasyon ve interaktif velocity eğrisi görünümü."""

from typing import Dict, List

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QComboBox,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QSlider,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from src.ui.widgets.velocity_curve_graph import VelocityCurveGraphWidget
from src.utils.i18n import t


class MidiCalibrationView(QWidget):
    """MIDI-In port seçimi, kalibrasyon profilleri, 5 kademeli yakalama ve eğri grafiği."""

    calib_profile_changed = pyqtSignal(str)
    save_calib_profile_requested = pyqtSignal()
    delete_calib_profile_requested = pyqtSignal()
    midi_in_port_changed = pyqtSignal(str)
    refresh_midi_in_requested = pyqtSignal()
    start_listening_requested = pyqtSignal(str)
    confirm_listening_requested = pyqtSignal(str)
    apply_calibration_requested = pyqtSignal()
    curve_interacted = pyqtSignal()
    preset_requested = pyqtSignal(str)

    def __init__(
        self,
        calib_profiles: List[str],
        current_calib_profile: str,
        calib_profile_data: Dict,
        parent: QWidget = None,
    ) -> None:
        super().__init__(parent)
        self.calibration_rows: Dict[str, Dict] = {}

        layout = QVBoxLayout(self)
        layout.setContentsMargins(6, 6, 6, 6)

        layout.addLayout(self._build_profile_bar(calib_profiles, current_calib_profile))
        layout.addLayout(self._build_device_bar())

        self.lbl_calib_status = QLabel("")
        self.lbl_calib_status.setVisible(False)

        calib_splitter = QSplitter(Qt.Orientation.Horizontal)
        calib_splitter.setChildrenCollapsible(False)
        calib_splitter.addWidget(self._build_left_capture_panel(calib_profile_data))
        calib_splitter.addWidget(self._build_right_graph_panel(calib_profile_data))
        calib_splitter.setStretchFactor(0, 2)
        calib_splitter.setStretchFactor(1, 3)
        calib_splitter.setSizes([360, 620])
        layout.addWidget(calib_splitter, 1)
        self.retranslate_ui()

    def _build_profile_bar(self, calib_profiles: List[str], current_name: str) -> QHBoxLayout:
        hl_prof = QHBoxLayout()
        self.lbl_calib_profile = QLabel()
        hl_prof.addWidget(self.lbl_calib_profile)
        self.cmb_calib_profile = QComboBox()
        self.cmb_calib_profile.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.cmb_calib_profile.addItems(calib_profiles)
        self.cmb_calib_profile.setCurrentText(current_name)
        self.cmb_calib_profile.currentTextChanged.connect(self.calib_profile_changed.emit)
        hl_prof.addWidget(self.cmb_calib_profile)

        self.inp_new_calib_profile = QLineEdit()
        self.inp_new_calib_profile.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        hl_prof.addWidget(self.inp_new_calib_profile)

        self.btn_save_calib_prof = QPushButton()
        self.btn_save_calib_prof.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_save_calib_prof.clicked.connect(self.save_calib_profile_requested.emit)
        hl_prof.addWidget(self.btn_save_calib_prof)

        self.btn_del_calib_prof = QPushButton()
        self.btn_del_calib_prof.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_del_calib_prof.clicked.connect(self.delete_calib_profile_requested.emit)
        hl_prof.addWidget(self.btn_del_calib_prof)
        return hl_prof

    def _build_device_bar(self) -> QHBoxLayout:
        hl_dev = QHBoxLayout()
        self.cmb_midi_in = QComboBox()
        self.cmb_midi_in.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.cmb_midi_in.currentTextChanged.connect(self.midi_in_port_changed.emit)

        self.btn_refresh = QPushButton()
        self.btn_refresh.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_refresh.clicked.connect(self.refresh_midi_in_requested.emit)

        self.lbl_midi_in = QLabel()
        hl_dev.addWidget(self.lbl_midi_in)
        hl_dev.addWidget(self.cmb_midi_in, 1)
        hl_dev.addWidget(self.btn_refresh)
        return hl_dev

    def _build_left_capture_panel(self, calib_data: Dict) -> QWidget:
        left_w = QWidget()
        left_w.setMinimumWidth(275)
        left_vl = QVBoxLayout(left_w)
        left_vl.setContentsMargins(0, 0, 4, 0)

        self.grp_calib = QGroupBox()
        vl_calib = QVBoxLayout(self.grp_calib)
        self._level_labels: Dict[str, QLabel] = {}
        for level in ("En Hafif", "Hafif", "Normal", "Ağır", "En Ağır"):
            row_layout = QHBoxLayout()
            lbl = QLabel(level)
            lbl.setMinimumWidth(75)
            self._level_labels[level] = lbl
            val = calib_data.get(level, "-")
            val_lbl = QLabel(str(val))
            val_lbl.setMinimumWidth(42)
            val_lbl.setStyleSheet("font-weight: bold; color: #ffd166;")
            listen_btn = QPushButton()
            listen_btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            confirm_btn = QPushButton()
            confirm_btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            confirm_btn.setEnabled(False)
            listen_btn.clicked.connect(lambda _checked=False, lv=level: self.start_listening_requested.emit(lv))
            confirm_btn.clicked.connect(lambda _checked=False, lv=level: self.confirm_listening_requested.emit(lv))
            for w in (lbl, val_lbl, listen_btn, confirm_btn):
                row_layout.addWidget(w)
            vl_calib.addLayout(row_layout)
            self.calibration_rows[level] = {
                "val_lbl": val_lbl,
                "listen_btn": listen_btn,
                "confirm_btn": confirm_btn,
                "current_val": val if val != "-" else None,
            }
        left_vl.addWidget(self.grp_calib)

        self.btn_save_calib = QPushButton()
        self.btn_save_calib.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_save_calib.setStyleSheet("background-color: #2a9d8f; font-weight: bold; color: white; padding: 8px;")
        self.btn_save_calib.clicked.connect(self.apply_calibration_requested.emit)
        left_vl.addWidget(self.btn_save_calib)
        left_vl.addStretch()
        return left_w

    def _build_right_graph_panel(self, calib_data: Dict) -> QWidget:
        right_w = QWidget()
        right_w.setMinimumWidth(340)
        right_vl = QVBoxLayout(right_w)
        right_vl.setContentsMargins(4, 0, 0, 0)

        self.grp_graph = QGroupBox()
        vl_graph = QVBoxLayout(self.grp_graph)

        self.calib_graph = VelocityCurveGraphWidget()
        self.calib_graph.load_from_profile_dict(calib_data)
        self.calib_graph.curve_changed.connect(self.curve_interacted.emit)
        vl_graph.addWidget(self.calib_graph, 1)

        hl_slope_slider = QHBoxLayout()
        self.lbl_global_slope = QLabel()
        hl_slope_slider.addWidget(self.lbl_global_slope)
        self.sld_global_slope = QSlider(Qt.Orientation.Horizontal)
        self.sld_global_slope.setRange(-200, 200)
        self.sld_global_slope.setValue(0)
        self.sld_global_slope.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.lbl_global_slope_val = QLabel("0.00")
        self.lbl_global_slope_val.setMinimumWidth(45)
        self.lbl_global_slope_val.setStyleSheet("color: #48cae4; font-weight: bold;")
        self.sld_global_slope.valueChanged.connect(self._on_global_slope_slide)
        hl_slope_slider.addWidget(self.sld_global_slope, 1)
        hl_slope_slider.addWidget(self.lbl_global_slope_val)
        vl_graph.addLayout(hl_slope_slider)

        hl_presets = QHBoxLayout()
        self.lbl_presets = QLabel()
        hl_presets.addWidget(self.lbl_presets)
        self._preset_buttons: Dict[str, QPushButton] = {}
        for code_p in ("linear", "soft", "hard", "scurve"):
            b_p = QPushButton()
            b_p.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            b_p.clicked.connect(lambda _=False, cp=code_p: self.preset_requested.emit(cp))
            hl_presets.addWidget(b_p)
            self._preset_buttons[code_p] = b_p
        vl_graph.addLayout(hl_presets)
        right_vl.addWidget(self.grp_graph, 1)
        return right_w

    def retranslate_ui(self) -> None:
        """MIDI kalibrasyon sekmesi metinlerini aktif dile göre günceller."""
        self.lbl_calib_profile.setText(t("calib.profile"))
        self.inp_new_calib_profile.setPlaceholderText(t("calib.new_placeholder"))
        self.btn_save_calib_prof.setText(t("calib.save_as"))
        self.btn_del_calib_prof.setText(t("common.delete"))
        self.lbl_midi_in.setText(t("calib.midi_in"))
        self.btn_refresh.setText(t("calib.refresh_devices"))
        self.grp_calib.setTitle(t("calib.capture_group"))
        for level, lbl in self._level_labels.items():
            lbl.setText(t(f"calib.levels.{level}"))
            row = self.calibration_rows[level]
            row["listen_btn"].setText(t("calib.listen"))
            row["confirm_btn"].setText(t("calib.confirm"))
        self.btn_save_calib.setText(t("calib.save_apply"))
        self.grp_graph.setTitle(t("calib.graph_group"))
        self.lbl_global_slope.setText(t("calib.global_slope"))
        self.lbl_presets.setText(t("calib.presets"))
        for code_p, btn in self._preset_buttons.items():
            btn.setText(t(f"calib.preset_{code_p}"))
        self.calib_graph.update()

    def _on_global_slope_slide(self, v: int) -> None:
        sv = v / 100.0
        self.lbl_global_slope_val.setText(f"{sv:+.2f}")
        self.calib_graph.set_all_slopes(sv)
