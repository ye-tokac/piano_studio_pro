"""Ses motoru seçimi, çıkış hedefi, Multi-Sample ses paketi ve FX profil yönetim sol paneli."""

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


class EngineRoutingPanel(QWidget):
    """Ses motoru sürücü seçimi, çıkış aygıtı, .pspk paketi, SFZ ve FX profil barları."""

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

        left_vl.addWidget(self._build_engine_group(sfz_path, midi_ports))
        left_vl.addWidget(self._build_pack_group(sample_pack_path, pack_status))
        left_vl.addWidget(self._build_fx_profile_group(fx_profiles, active_fx_profile))
        left_vl.addStretch()

    def _build_engine_group(self, sfz_path: str, midi_ports: List[str]) -> QGroupBox:
        grp_engine = QGroupBox("Ses Motoru & Çıkış Konfigürasyonu")
        vl_eng = QVBoxLayout(grp_engine)
        self.rb_drv_sampler = QRadioButton("🎹 1. Stüdyo Multi-Sample Motoru (C++)")
        self.rb_drv_sfizz = QRadioButton("🎼 2. SFZ Motoru (sfizz + Pedalboard)")
        self.rb_drv_carla = QRadioButton("🎛️ 3. Carla / Harici MIDI (Sessiz)")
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
        btn_refresh_aud = QPushButton("🔄 Yenile")
        btn_refresh_aud.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        btn_refresh_aud.clicked.connect(self.refresh_audio_targets_requested.emit)
        hl_aud.addWidget(self.cmb_audio_target, 1)
        hl_aud.addWidget(btn_refresh_aud)
        fl_sub.addRow("Ses Çıkışı:", hl_aud)

        hl_sfz = QHBoxLayout()
        self.inp_sfz_path = QLineEdit(sfz_path)
        self.inp_sfz_path.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        btn_browse_sfz = QPushButton("SFZ Seç...")
        btn_browse_sfz.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        btn_browse_sfz.clicked.connect(self.browse_sfz_requested.emit)
        hl_sfz.addWidget(self.inp_sfz_path)
        hl_sfz.addWidget(btn_browse_sfz)
        fl_sub.addRow("SFZ Dosyası:", hl_sfz)

        self.cmb_midi_port = QComboBox()
        self.cmb_midi_port.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.cmb_midi_port.addItems(midi_ports)
        self.cmb_midi_port.currentTextChanged.connect(self.midi_out_port_changed.emit)
        fl_sub.addRow("Harici Çıkış:", self.cmb_midi_port)
        vl_eng.addLayout(fl_sub)
        return grp_engine

    def _build_pack_group(self, sample_pack_path: str, pack_status: Dict[str, Any]) -> QGroupBox:
        grp_pack = QGroupBox("📦 Multi-Sample Ses Paketi (.pspk)")
        vl_pk = QVBoxLayout(grp_pack)

        hl_sel = QHBoxLayout()
        hl_sel.addWidget(QLabel("Kütüphane:"))
        self.cmb_sample_pack = QComboBox()
        self.cmb_sample_pack.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.cmb_sample_pack.currentIndexChanged.connect(self._on_pack_combo_changed)
        hl_sel.addWidget(self.cmb_sample_pack, 1)
        vl_pk.addLayout(hl_sel)

        hl_path = QHBoxLayout()
        self.inp_pack_path = QLineEdit(sample_pack_path or str(pack_status.get("path", "")))
        self.inp_pack_path.setPlaceholderText("data/piano_multisample_pack.pspk")
        self.inp_pack_path.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        btn_browse = QPushButton("Paket Seç...")
        btn_browse.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        btn_browse.clicked.connect(self.browse_sample_pack_requested.emit)
        hl_path.addWidget(self.inp_pack_path, 1)
        hl_path.addWidget(btn_browse)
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
        self.update_pack_status(pack_status)

        hl_btns = QHBoxLayout()
        btn_reload = QPushButton("🔄 Paketi Yeniden Yükle")
        btn_reload.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        btn_reload.setStyleSheet("background-color: #1d3557; color: #a8dadc; font-weight: bold;")
        btn_reload.clicked.connect(self.reload_sample_pack_requested.emit)
        hl_btns.addWidget(btn_reload)
        vl_pk.addLayout(hl_btns)

        btn_export_88 = QPushButton("🎙️ Tüm 88 Tuşu Tek Tek WAV Kaydet")
        btn_export_88.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        btn_export_88.setStyleSheet("background-color: #264653; color: #ffd166; font-weight: bold; padding: 5px;")
        btn_export_88.clicked.connect(self.export_88_wav_requested.emit)
        vl_pk.addWidget(btn_export_88)
        return grp_pack

    def _on_pack_combo_changed(self, idx: int) -> None:
        if idx < 0:
            return
        pack_path = self.cmb_sample_pack.itemData(idx)
        if isinstance(pack_path, str) and pack_path:
            self.sample_pack_selected.emit(pack_path)

    def set_available_sample_packs(self, packs: List[Dict[str, Any]], active_path: str = "") -> None:
        """Mevcut `.pspk` kütüphanelerini açılır listeye doldurur ve aktif olanı seçer."""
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
        """Ses paketi durum ve doğrudan kütüphane atıf etiketlerini günceller."""
        if status.get("loaded") or status.get("total_clips", 0) > 0:
            name = status.get("name") or "Multi-Sample Paketi"
            roots = int(status.get("root_notes", 0))
            layers = int(status.get("velocity_layers", 0))
            lic = status.get("license", "")
            lic_txt = f" | {lic}" if lic else ""
            state_icon = "✅" if status.get("ready") else "⏳"
            self.lbl_pack_status.setText(f"{state_icon} {name} ({roots} kök nota × {layers} katman{lic_txt})")
            self.lbl_pack_status.setStyleSheet("color: #06d6a0; font-size: 11px; font-weight: bold;")
            attrib = str(status.get("attribution", "") or "").strip()
            if attrib:
                self.lbl_pack_attribution.setText(f"📜 Atıf & Lisans: {attrib}")
                self.lbl_pack_attribution.setVisible(True)
            elif lic:
                self.lbl_pack_attribution.setText(f"📜 Lisans: {lic}")
                self.lbl_pack_attribution.setVisible(True)
            else:
                self.lbl_pack_attribution.setVisible(False)
        else:
            self.lbl_pack_status.setText(
                "⏳ Ses paketi bekleniyor (data/piano_multisample_pack.pspk). "
                "Hazır olduğunuzda tools/fetch_bitklavier.py veya tools/build_sample_pack.py ile oluşturabilirsiniz."
            )
            self.lbl_pack_status.setStyleSheet("color: #ffd166; font-size: 11px;")
            self.lbl_pack_attribution.setVisible(False)

    def _build_fx_profile_group(self, fx_profiles: List[str], active_fxp: str) -> QGroupBox:
        grp_fx_prof = QGroupBox("🎛️ Pedalboard Efekt (FX) Profilleri (Ortak)")
        vl_fxp = QVBoxLayout(grp_fx_prof)
        hl_fxp1 = QHBoxLayout()
        hl_fxp1.addWidget(QLabel("FX Profili:"))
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
        self.inp_new_fx_profile.setPlaceholderText("Yeni efekt profili adı...")
        self.inp_new_fx_profile.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        self.inp_new_fx_profile.returnPressed.connect(self.save_fx_profile_requested.emit)
        btn_save_fxp = QPushButton("💾 Kaydet")
        btn_save_fxp.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        btn_save_fxp.setStyleSheet("background-color: #0077b6; color: white; font-weight: bold;")
        btn_save_fxp.clicked.connect(self.save_fx_profile_requested.emit)
        btn_del_fxp = QPushButton("🗑️ Sil")
        btn_del_fxp.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        btn_del_fxp.clicked.connect(self.delete_fx_profile_requested.emit)
        hl_fxp2.addWidget(self.inp_new_fx_profile, 1)
        hl_fxp2.addWidget(btn_save_fxp)
        hl_fxp2.addWidget(btn_del_fxp)
        vl_fxp.addLayout(hl_fxp2)

        btn_reset_fx = QPushButton("🔄 Tüm Pedalboard Efektlerini Sıfırla")
        btn_reset_fx.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        btn_reset_fx.clicked.connect(self.reset_fx_requested.emit)
        vl_fxp.addWidget(btn_reset_fx)
        return grp_fx_prof
