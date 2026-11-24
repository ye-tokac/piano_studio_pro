"""Ses motoru seçimi, çıkış hedefi, Piano162 V2 ve ses/FX profil yönetim sol paneli."""

from typing import List

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QCheckBox,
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
    """Ses motoru sürücü seçimi, çıkış aygıtı, SFZ, V2 Hibrit ve profil barları."""

    driver_selected = pyqtSignal(str)
    audio_target_changed = pyqtSignal()
    refresh_audio_targets_requested = pyqtSignal()
    browse_sfz_requested = pyqtSignal()
    midi_out_port_changed = pyqtSignal(str)
    sound_profile_changed = pyqtSignal(str)
    save_sound_profile_requested = pyqtSignal()
    delete_sound_profile_requested = pyqtSignal()
    export_88_wav_requested = pyqtSignal()
    hybrid_v2_toggled = pyqtSignal(bool)
    hybrid_v2_preset_requested = pyqtSignal(str)
    fx_profile_changed = pyqtSignal(str)
    save_fx_profile_requested = pyqtSignal()
    delete_fx_profile_requested = pyqtSignal()
    reset_fx_requested = pyqtSignal()
    extreme_mode_toggled = pyqtSignal(bool)
    reset_synth_requested = pyqtSignal()

    def __init__(
        self,
        sfz_path: str,
        midi_ports: List[str],
        sound_profiles: List[str],
        active_sound_profile: str,
        fx_profiles: List[str],
        active_fx_profile: str,
        has_v2: bool,
        v2_enabled: bool,
        parent: QWidget = None,
    ) -> None:
        super().__init__(parent)
        self.setMinimumWidth(285)
        left_vl = QVBoxLayout(self)

        left_vl.addWidget(self._build_engine_group(sfz_path, midi_ports))
        left_vl.addWidget(self._build_sound_profile_group(sound_profiles, active_sound_profile))
        left_vl.addWidget(self._build_v2_group(has_v2, v2_enabled))
        left_vl.addWidget(self._build_fx_profile_group(fx_profiles, active_fx_profile))
        left_vl.addWidget(self._build_extreme_group())
        left_vl.addStretch()

    def _build_engine_group(self, sfz_path: str, midi_ports: List[str]) -> QGroupBox:
        grp_engine = QGroupBox("Ses Motoru & Çıkış Konfigürasyonu")
        vl_eng = QVBoxLayout(grp_engine)
        self.rb_drv_synth = QRadioButton("⚡ 1. Fiziksel Piyano Motoru")
        self.rb_drv_sfizz = QRadioButton("🎼 2. SFZ Motoru (sfizz + Pedalboard)")
        self.rb_drv_carla = QRadioButton("🎛️ 3. Carla / Harici MIDI (Sessiz)")
        for rb, m_code in (
            (self.rb_drv_synth, "custom_synth"),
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

    def _build_sound_profile_group(self, sound_profiles: List[str], active_sp: str) -> QGroupBox:
        grp_snd_prof = QGroupBox("🎹 Fiziksel Ses Tasarımı Profilleri")
        vl_sp = QVBoxLayout(grp_snd_prof)
        hl_sp1 = QHBoxLayout()
        hl_sp1.addWidget(QLabel("Ses Profili:"))
        self.cmb_sound_profile = QComboBox()
        self.cmb_sound_profile.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.cmb_sound_profile.addItems(sound_profiles)
        if self.cmb_sound_profile.findText(active_sp) >= 0:
            self.cmb_sound_profile.setCurrentText(active_sp)
        self.cmb_sound_profile.currentTextChanged.connect(self.sound_profile_changed.emit)
        hl_sp1.addWidget(self.cmb_sound_profile, 1)
        vl_sp.addLayout(hl_sp1)

        hl_sp2 = QHBoxLayout()
        self.inp_new_sound_profile = QLineEdit()
        self.inp_new_sound_profile.setPlaceholderText("Yeni ses profili adı...")
        self.inp_new_sound_profile.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        self.inp_new_sound_profile.returnPressed.connect(self.save_sound_profile_requested.emit)
        btn_save_sp = QPushButton("💾 Kaydet")
        btn_save_sp.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        btn_save_sp.setStyleSheet("background-color: #2a9d8f; color: white; font-weight: bold;")
        btn_save_sp.clicked.connect(self.save_sound_profile_requested.emit)
        btn_del_sp = QPushButton("🗑️ Sil")
        btn_del_sp.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        btn_del_sp.clicked.connect(self.delete_sound_profile_requested.emit)
        hl_sp2.addWidget(self.inp_new_sound_profile, 1)
        hl_sp2.addWidget(btn_save_sp)
        hl_sp2.addWidget(btn_del_sp)
        vl_sp.addLayout(hl_sp2)

        btn_export_88 = QPushButton("🎙️ Tüm 88 Tuşu Tek Tek WAV Kaydet")
        btn_export_88.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        btn_export_88.setStyleSheet("background-color: #264653; color: #ffd166; font-weight: bold; padding: 5px;")
        btn_export_88.clicked.connect(self.export_88_wav_requested.emit)
        vl_sp.addWidget(btn_export_88)
        return grp_snd_prof

    def _build_v2_group(self, has_v2: bool, v2_enabled: bool) -> QGroupBox:
        grp_v2 = QGroupBox("🎯 Piano in 162 — V2 Hibrit Steinway Motoru")
        vl_v2 = QVBoxLayout(grp_v2)
        self.chk_p162_v2 = QCheckBox("V2 Hibrit Motoru Aktif Et (Gerçek Atak + 48 Zarf)")
        self.chk_p162_v2.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.chk_p162_v2.setEnabled(has_v2)
        self.chk_p162_v2.setChecked(bool(has_v2 and v2_enabled))
        self.chk_p162_v2.setStyleSheet("color: #06d6a0; font-weight: bold;")
        self.chk_p162_v2.toggled.connect(self.hybrid_v2_toggled.emit)
        vl_v2.addWidget(self.chk_p162_v2)

        st_txt = (
            "✅ V2 Hibrit Model Yüklü (88 tuş | 120ms gerçek atak)"
            if has_v2
            else "⚠️ data/piano162_v2_model.npz bulunamadı"
        )
        lbl_v2_st = QLabel(st_txt)
        lbl_v2_st.setStyleSheet("color: #8ecae6; font-size: 11px;")
        vl_v2.addWidget(lbl_v2_st)

        hl_v2_btns = QHBoxLayout()
        btn_v2_close = QPushButton("🎹 Close (Yakın)")
        btn_v2_close.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        btn_v2_close.setEnabled(has_v2)
        btn_v2_close.setStyleSheet("background-color: #1d3557; color: #ffd166; font-weight: bold;")
        btn_v2_close.clicked.connect(lambda: self.hybrid_v2_preset_requested.emit("close"))
        btn_v2_conc = QPushButton("🏛️ Concert (Oda)")
        btn_v2_conc.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        btn_v2_conc.setEnabled(has_v2)
        btn_v2_conc.setStyleSheet("background-color: #264653; color: #a8dadc; font-weight: bold;")
        btn_v2_conc.clicked.connect(lambda: self.hybrid_v2_preset_requested.emit("concert"))
        hl_v2_btns.addWidget(btn_v2_close)
        hl_v2_btns.addWidget(btn_v2_conc)
        vl_v2.addLayout(hl_v2_btns)
        return grp_v2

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

    def _build_extreme_group(self) -> QGroupBox:
        grp_ext_all = QGroupBox("🔥 Ekstrem Deneysel Mod & Sıfırlama")
        vl_ext = QVBoxLayout(grp_ext_all)
        self.btn_unleash_all = QPushButton("🔥 TÜM SINIRLARI KALDIR: EKSTREM MOD (AÇ / KAPAT)")
        self.btn_unleash_all.setCheckable(True)
        self.btn_unleash_all.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_unleash_all.setStyleSheet(
            "QPushButton { background-color: #3d2817; color: #ffb703; font-weight: bold; padding: 8px; border: 1px solid #fb8500; } "
            "QPushButton:checked { background-color: #d62828; color: #ffffff; border: 2px solid #fcbf49; }"
        )
        self.btn_unleash_all.toggled.connect(self.extreme_mode_toggled.emit)
        vl_ext.addWidget(self.btn_unleash_all)

        btn_reset_synth = QPushButton("🔄 Tüm Fiziksel ve Mekanik Ayarları Sıfırla")
        btn_reset_synth.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        btn_reset_synth.clicked.connect(self.reset_synth_requested.emit)
        vl_ext.addWidget(btn_reset_synth)
        return grp_ext_all
