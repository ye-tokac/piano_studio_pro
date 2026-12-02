"""Audio engine selection, output target, Multi-Sample sound pack, and FX profile management left panel."""

from __future__ import annotations

from typing import Any, Dict, List

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QComboBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QRadioButton,
    QVBoxLayout,
    QWidget,
)


from src.utils.i18n import t


class EngineRoutingPanel(QWidget):
    """Audio engine driver selection, output device, .pspk pack, SFZ, and FX profile controls."""

    driver_selected = pyqtSignal(str)
    audio_target_changed = pyqtSignal()
    refresh_audio_targets_requested = pyqtSignal()
    sample_pack_selected = pyqtSignal(str)
    browse_sample_pack_requested = pyqtSignal()
    reload_sample_pack_requested = pyqtSignal()
    browse_sfz_requested = pyqtSignal()
    midi_out_port_changed = pyqtSignal(str)
    export_88_wav_requested = pyqtSignal()
    fx_profile_changed = pyqtSignal(str)
    save_fx_profile_requested = pyqtSignal()
    about_requested = pyqtSignal()
    delete_fx_profile_requested = pyqtSignal()
    reset_fx_requested = pyqtSignal()

    def __init__(
        self,
        sample_pack_path: str,
        pack_status: Dict[str, Any],
        sfz_path: str,
        midi_ports: List[str],
        fx_profiles: List[str],
        active_fx_profile: str,
        parent: QWidget = None,
    ) -> None:
        super().__init__(parent)
        self.setMinimumWidth(290)
        left_vl = QVBoxLayout(self)

        self._last_pack_status: Dict[str, Any] = dict(pack_status)
        left_vl.addWidget(self._build_engine_group(sfz_path, midi_ports))
        left_vl.addWidget(self._build_pack_group(sample_pack_path, pack_status))
        left_vl.addWidget(self._build_fx_profile_group(fx_profiles, active_fx_profile))
        left_vl.addStretch()
        self.retranslate_ui()

    def _build_engine_group(self, sfz_path: str, midi_ports: List[str]) -> QGroupBox:
        self.grp_engine = QGroupBox()
        vl_eng = QVBoxLayout(self.grp_engine)
        self.rb_drv_sampler = QRadioButton()
        self.rb_drv_sfizz = QRadioButton()
        self.rb_drv_carla = QRadioButton()
        for rb, m_code in (
            (self.rb_drv_sampler, "multisample"),
            (self.rb_drv_sfizz, "sfizz_builtin"),
            (self.rb_drv_carla, "carla_external"),
        ):
            rb.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            rb.toggled.connect(lambda checked, mc=m_code: self.driver_selected.emit(mc) if checked else None)
            vl_eng.addWidget(rb)

        fl_sub = QFormLayout()
        hl_aud = QHBoxLayout()
        self.cmb_audio_target = QComboBox()
        self.cmb_audio_target.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.cmb_audio_target.currentTextChanged.connect(lambda _: self.audio_target_changed.emit())
        self.btn_refresh_aud = QPushButton()
        self.btn_refresh_aud.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_refresh_aud.clicked.connect(self.refresh_audio_targets_requested.emit)
        hl_aud.addWidget(self.cmb_audio_target, 1)
        hl_aud.addWidget(self.btn_refresh_aud)
        self.lbl_audio_out = QLabel()
        fl_sub.addRow(self.lbl_audio_out, hl_aud)

        hl_sfz = QHBoxLayout()
        self.inp_sfz_path = QLineEdit(sfz_path)
        self.inp_sfz_path.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        self.btn_browse_sfz = QPushButton()
        self.btn_browse_sfz.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_browse_sfz.clicked.connect(self.browse_sfz_requested.emit)
        hl_sfz.addWidget(self.inp_sfz_path)
        hl_sfz.addWidget(self.btn_browse_sfz)
        self.lbl_sfz_file = QLabel()
        fl_sub.addRow(self.lbl_sfz_file, hl_sfz)

        self.cmb_midi_port = QComboBox()
        self.cmb_midi_port.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.cmb_midi_port.addItems(midi_ports)
        self.cmb_midi_port.currentTextChanged.connect(self.midi_out_port_changed.emit)
        self.lbl_ext_out = QLabel()
        fl_sub.addRow(self.lbl_ext_out, self.cmb_midi_port)
        vl_eng.addLayout(fl_sub)
        return self.grp_engine

    def _build_pack_group(self, sample_pack_path: str, pack_status: Dict[str, Any]) -> QGroupBox:
        self.grp_pack = QGroupBox()
        vl_pk = QVBoxLayout(self.grp_pack)

        hl_sel = QHBoxLayout()
        self.lbl_pack_library = QLabel()
        hl_sel.addWidget(self.lbl_pack_library)
        self.cmb_sample_pack = QComboBox()
        self.cmb_sample_pack.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.cmb_sample_pack.currentIndexChanged.connect(self._on_pack_combo_changed)
        hl_sel.addWidget(self.cmb_sample_pack, 1)
        vl_pk.addLayout(hl_sel)

        hl_path = QHBoxLayout()
        self.inp_pack_path = QLineEdit(sample_pack_path or str(pack_status.get("path", "")))
        self.inp_pack_path.setPlaceholderText("data/piano_multisample_pack.pspk")
        self.inp_pack_path.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        self.btn_browse_pack = QPushButton()
        self.btn_browse_pack.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_browse_pack.clicked.connect(self.browse_sample_pack_requested.emit)
        hl_path.addWidget(self.inp_pack_path, 1)
        hl_path.addWidget(self.btn_browse_pack)
        vl_pk.addLayout(hl_path)

        self.lbl_pack_status = QLabel()
        self.lbl_pack_status.setWordWrap(True)
        vl_pk.addWidget(self.lbl_pack_status)

        self.lbl_pack_attribution = QLabel()
        self.lbl_pack_attribution.setWordWrap(True)
        self.lbl_pack_attribution.setStyleSheet(
            "color: #cbd5e1; background-color: #161b26; border: 1px solid #2b3548; "
            "border-radius: 4px; padding: 5px 7px; font-size: 11px;"
        )
        vl_pk.addWidget(self.lbl_pack_attribution)
        self.btn_licenses = QPushButton()
        self.btn_licenses.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_licenses.setStyleSheet(
            "font-size: 11px; padding: 4px 8px; color: #93c5fd; "
            "background-color: #161b26; border: 1px solid #2b3548; border-radius: 4px;"
        )
        self.btn_licenses.clicked.connect(self.about_requested.emit)
        vl_pk.addWidget(self.btn_licenses)
        self.update_pack_status(pack_status)

        hl_btns = QHBoxLayout()
        self.btn_reload_pack = QPushButton()
        self.btn_reload_pack.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_reload_pack.setStyleSheet("background-color: #1d3557; color: #a8dadc; font-weight: bold;")
        self.btn_reload_pack.clicked.connect(self.reload_sample_pack_requested.emit)
        hl_btns.addWidget(self.btn_reload_pack)
        vl_pk.addLayout(hl_btns)

        self.btn_export_88 = QPushButton()
        self.btn_export_88.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_export_88.setStyleSheet("background-color: #264653; color: #ffd166; font-weight: bold; padding: 5px;")
        self.btn_export_88.clicked.connect(self.export_88_wav_requested.emit)
        vl_pk.addWidget(self.btn_export_88)
        return self.grp_pack

    def _on_pack_combo_changed(self, idx: int) -> None:
        if idx < 0:
            return
        pack_path = self.cmb_sample_pack.itemData(idx)
        if isinstance(pack_path, str) and pack_path:
            self.sample_pack_selected.emit(pack_path)

    def set_available_sample_packs(self, packs: List[Dict[str, Any]], active_path: str = "") -> None:
        """Populate the combo box with available `.pspk` libraries and select the active one."""
        self.cmb_sample_pack.blockSignals(True)
        self.cmb_sample_pack.clear()
        norm_active = active_path.strip()
        selected_idx = -1
        for idx, pack in enumerate(packs):
            name = str(pack.get("name", ""))
            lic = str(pack.get("license", ""))
            label = f"{name} ({lic})" if lic else name
            path = str(pack.get("path", ""))
            self.cmb_sample_pack.addItem(label, path)
            if norm_active and path == norm_active:
                selected_idx = idx
        if selected_idx >= 0:
            self.cmb_sample_pack.setCurrentIndex(selected_idx)
        elif self.cmb_sample_pack.count() > 0:
            self.cmb_sample_pack.setCurrentIndex(0)
        self.cmb_sample_pack.blockSignals(False)

    def update_pack_status(self, status: Dict[str, Any]) -> None:
        """Update sound pack status and library attribution labels."""
        self._last_pack_status = dict(status)
        if status.get("loaded") or status.get("total_clips", 0) > 0:
            name = status.get("name") or t("engine.pack_default_name")
            roots = int(status.get("root_notes", 0))
            layers = int(status.get("velocity_layers", 0))
            lic = status.get("license", "")
            lic_txt = f" | {lic}" if lic else ""
            state_icon = "✅" if status.get("ready") else "⏳"
            self.lbl_pack_status.setText(
                t("engine.pack_status", icon=state_icon, name=name, roots=roots, layers=layers, lic=lic_txt)
            )
            self.lbl_pack_status.setStyleSheet("color: #06d6a0; font-size: 11px; font-weight: bold;")
            attrib = str(status.get("attribution", "") or "").strip()
            if attrib:
                full_attrib = f"{attrib} ({lic})" if (lic and lic not in attrib) else attrib
                self.lbl_pack_attribution.setText(t("engine.pack_attrib", attrib=full_attrib))
                self.lbl_pack_attribution.setVisible(True)
            elif lic:
                self.lbl_pack_attribution.setText(t("engine.pack_license", lic=lic))
                self.lbl_pack_attribution.setVisible(True)
            else:
                self.lbl_pack_attribution.setVisible(False)
        else:
            self.lbl_pack_status.setText(t("engine.pack_waiting"))
            self.lbl_pack_status.setStyleSheet("color: #ffd166; font-size: 11px;")
            self.lbl_pack_attribution.setVisible(False)

    def _build_fx_profile_group(self, fx_profiles: List[str], active_fxp: str) -> QGroupBox:
        self.grp_fx_prof = QGroupBox()
        vl_fxp = QVBoxLayout(self.grp_fx_prof)
        hl_fxp1 = QHBoxLayout()
        self.lbl_fx_profile = QLabel()
        hl_fxp1.addWidget(self.lbl_fx_profile)
        self.cmb_fx_profile = QComboBox()
        self.cmb_fx_profile.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.cmb_fx_profile.addItems(fx_profiles)
        if self.cmb_fx_profile.findText(active_fxp) >= 0:
            self.cmb_fx_profile.setCurrentText(active_fxp)
        self.cmb_fx_profile.currentTextChanged.connect(self.fx_profile_changed.emit)
        hl_fxp1.addWidget(self.cmb_fx_profile, 1)
        vl_fxp.addLayout(hl_fxp1)

        hl_fxp2 = QHBoxLayout()
        self.inp_new_fx_profile = QLineEdit()
        self.inp_new_fx_profile.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        self.inp_new_fx_profile.returnPressed.connect(self.save_fx_profile_requested.emit)
        self.btn_save_fxp = QPushButton()
        self.btn_save_fxp.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_save_fxp.setStyleSheet("background-color: #0077b6; color: white; font-weight: bold;")
        self.btn_save_fxp.clicked.connect(self.save_fx_profile_requested.emit)
        self.btn_del_fxp = QPushButton()
        self.btn_del_fxp.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_del_fxp.clicked.connect(self.delete_fx_profile_requested.emit)
        hl_fxp2.addWidget(self.inp_new_fx_profile, 1)
        hl_fxp2.addWidget(self.btn_save_fxp)
        hl_fxp2.addWidget(self.btn_del_fxp)
        vl_fxp.addLayout(hl_fxp2)

        self.btn_reset_fx = QPushButton()
        self.btn_reset_fx.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_reset_fx.clicked.connect(self.reset_fx_requested.emit)
        vl_fxp.addWidget(self.btn_reset_fx)
        return self.grp_fx_prof

    def retranslate_ui(self) -> None:
        """Update all texts in the audio engine routing panel for the active language."""
        self.grp_engine.setTitle(t("engine.routing_group"))
        self.rb_drv_sampler.setText(t("engine.drv_sampler"))
        self.rb_drv_sfizz.setText(t("engine.drv_sfizz"))
        self.rb_drv_carla.setText(t("engine.drv_carla"))
        self.lbl_audio_out.setText(t("engine.audio_out"))
        self.btn_refresh_aud.setText(t("common.refresh"))
        self.lbl_sfz_file.setText(t("engine.sfz_file"))
        self.btn_browse_sfz.setText(t("engine.browse_sfz"))
        self.lbl_ext_out.setText(t("engine.ext_out"))
        self.grp_pack.setTitle(t("engine.pack_group"))
        self.lbl_pack_library.setText(t("engine.library"))
        self.btn_browse_pack.setText(t("engine.browse_pack"))
        self.btn_licenses.setText(t("engine.btn_licenses"))
        self.btn_reload_pack.setText(t("engine.reload_pack"))
        self.btn_export_88.setText(t("engine.export_88"))
        self.grp_fx_prof.setTitle(t("engine.fx_prof_group"))
        self.lbl_fx_profile.setText(t("engine.fx_profile"))
        self.inp_new_fx_profile.setPlaceholderText(t("engine.new_fx_placeholder"))
        self.btn_save_fxp.setText(t("common.save"))
        self.btn_del_fxp.setText(t("common.delete_icon"))
        self.btn_reset_fx.setText(t("engine.reset_all_fx"))
        self.update_pack_status(self._last_pack_status)
