"""Temel bilgisayar klavyesi haritası, üç pedal ayarı, nota toleransı ve ZIP yedekleme görünümü."""

from typing import Dict, Tuple

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFormLayout,
    QFrame,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)


class BaseKeyboardView(QWidget):
    """Genel PC klavye haritası, 3 pedal ayarları, nota toleransı ve veri yedekleme sekmesi."""

    pc_active_changed = pyqtSignal(int)
    base_map_item_edited = pyqtSignal(QTableWidgetItem)
    pick_base_key_requested = pyqtSignal()
    add_or_update_base_requested = pyqtSignal()
    delete_base_requested = pyqtSignal()
    reset_base_requested = pyqtSignal()
    pedal_ui_changed = pyqtSignal(str)
    assign_pedal_key_requested = pyqtSignal(str, QPushButton)
    note_tolerance_changed = pyqtSignal(int)
    export_zip_requested = pyqtSignal()
    import_zip_requested = pyqtSignal()

    def __init__(
        self,
        pc_keyboard_active: bool,
        pedals_cfg: Dict[str, Dict],
        note_tolerance_ms: int,
        parent: QWidget = None,
    ) -> None:
        super().__init__(parent)
        self.pedal_ui_refs: Dict[str, Tuple] = {}

        tab_layout = QVBoxLayout(self)
        tab_layout.setContentsMargins(4, 4, 4, 4)

        kb_splitter = QSplitter(Qt.Orientation.Horizontal)
        kb_splitter.setChildrenCollapsible(False)
        kb_splitter.addWidget(self._build_left_keymap_panel(pc_keyboard_active))
        kb_splitter.addWidget(self._build_right_settings_panel(pedals_cfg, note_tolerance_ms))
        kb_splitter.setStretchFactor(0, 1)
        kb_splitter.setStretchFactor(1, 1)
        tab_layout.addWidget(kb_splitter)

    def _build_left_keymap_panel(self, pc_keyboard_active: bool) -> QWidget:
        left_w = QWidget()
        left_w.setMinimumWidth(260)
        left_vl = QVBoxLayout(left_w)

        self.chk_pc_active = QCheckBox("Bilgisayar Klavyesini Aktif Et (Tuş Atamaları İçin)")
        self.chk_pc_active.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.chk_pc_active.setChecked(bool(pc_keyboard_active))
        self.chk_pc_active.stateChanged.connect(self.pc_active_changed.emit)
        left_vl.addWidget(self.chk_pc_active)

        left_vl.addWidget(QLabel("Genel Klavye Haritası: Çift tıklayarak doğrudan değiştirebilirsiniz."))
        self.tbl_base_map = QTableWidget(0, 2)
        self.tbl_base_map.setHorizontalHeaderLabels(["Klavye Tuşu", "Temel Nota (SPN)"])
        self.tbl_base_map.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.tbl_base_map.itemChanged.connect(self.base_map_item_edited.emit)
        left_vl.addWidget(self.tbl_base_map)

        hl_ctrl = QHBoxLayout()
        self.btn_base_pick_key = QPushButton("Tuş Yakala")
        self.btn_base_pick_key.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_base_pick_key.clicked.connect(self.pick_base_key_requested.emit)

        self.inp_base_spn = QLineEdit()
        self.inp_base_spn.setPlaceholderText("Nota yazın (Örn: C4)")
        self.inp_base_spn.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        self.inp_base_spn.returnPressed.connect(self.add_or_update_base_requested.emit)

        btn_update_base = QPushButton("Ekle / Güncelle")
        btn_update_base.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        btn_update_base.clicked.connect(self.add_or_update_base_requested.emit)

        btn_del_base = QPushButton("Sil")
        btn_del_base.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        btn_del_base.clicked.connect(self.delete_base_requested.emit)

        btn_reset_base = QPushButton("Varsayılana Sıfırla")
        btn_reset_base.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        btn_reset_base.clicked.connect(self.reset_base_requested.emit)

        for w in (self.btn_base_pick_key, self.inp_base_spn, btn_update_base, btn_del_base, btn_reset_base):
            hl_ctrl.addWidget(w)
        left_vl.addLayout(hl_ctrl)
        return left_w

    def _build_right_settings_panel(self, pedals_cfg: Dict[str, Dict], note_tolerance_ms: int) -> QScrollArea:
        right_scroll = QScrollArea()
        right_scroll.setWidgetResizable(True)
        right_scroll.setFrameShape(QFrame.Shape.NoFrame)

        right_w = QWidget()
        right_w.setMinimumWidth(300)
        right_vl = QVBoxLayout(right_w)
        right_vl.setSpacing(10)

        grp_pedals = QGroupBox("Üç Pedal Ayarları (Klavyeden Bağımsız Çalışır)")
        vl_ped = QVBoxLayout(grp_pedals)
        pedal_titles = {
            "sustain": "1. Sustain (Damper - CC 64)",
            "sostenuto": "2. Sostenuto (CC 66)",
            "soft": "3. Una Corda / Soft (CC 67)",
        }
        for p_key, title in pedal_titles.items():
            p_cfg = pedals_cfg[p_key]
            box = QGroupBox(title)
            hl = QHBoxLayout(box)

            chk_act = QCheckBox("Aktif")
            chk_act.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            chk_act.setChecked(bool(p_cfg["active"]))
            chk_act.stateChanged.connect(lambda _=0, pk=p_key: self.pedal_ui_changed.emit(pk))
            hl.addWidget(chk_act)

            cmb_mode = QComboBox()
            cmb_mode.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            cmb_mode.addItems(["hold", "toggle"])
            cmb_mode.setCurrentText(str(p_cfg["mode"]))
            cmb_mode.currentTextChanged.connect(lambda _="", pk=p_key: self.pedal_ui_changed.emit(pk))
            hl.addWidget(QLabel("Mod:"))
            hl.addWidget(cmb_mode)

            btn_key = QPushButton(f"Tuş: {p_cfg['key']}")
            btn_key.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            btn_key.clicked.connect(lambda _=False, pk=p_key, b=btn_key: self.assign_pedal_key_requested.emit(pk, b))
            hl.addWidget(btn_key)

            spn_on = QSpinBox()
            spn_on.setRange(0, 127)
            spn_on.setValue(int(p_cfg["val_on"]))
            spn_on.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
            spn_on.valueChanged.connect(lambda _=0, pk=p_key: self.pedal_ui_changed.emit(pk))
            hl.addWidget(QLabel("Açık:"))
            hl.addWidget(spn_on)

            spn_off = QSpinBox()
            spn_off.setRange(0, 127)
            spn_off.setValue(int(p_cfg["val_off"]))
            spn_off.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
            spn_off.valueChanged.connect(lambda _=0, pk=p_key: self.pedal_ui_changed.emit(pk))
            hl.addWidget(QLabel("Kapalı:"))
            hl.addWidget(spn_off)

            self.pedal_ui_refs[p_key] = (chk_act, cmb_mode, btn_key, spn_on, spn_off)
            vl_ped.addWidget(box)
        right_vl.addWidget(grp_pedals)

        grp_tol = QGroupBox("🎯 Eğitim & Şelale Nota Basma Toleransı")
        vl_tol = QVBoxLayout(grp_tol)
        fl_tol = QFormLayout()
        self.spn_note_tolerance = QSpinBox()
        self.spn_note_tolerance.setRange(20, 1000)
        self.spn_note_tolerance.setSingleStep(10)
        self.spn_note_tolerance.setValue(int(note_tolerance_ms))
        self.spn_note_tolerance.setSuffix(" ms")
        self.spn_note_tolerance.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        self.spn_note_tolerance.setToolTip(
            "Şelale ve eğitim modlarında doğru nota algılama zamanlama toleransı penceresi (ms)."
        )
        self.spn_note_tolerance.valueChanged.connect(self.note_tolerance_changed.emit)
        fl_tol.addRow("Zamanlama Toleransı:", self.spn_note_tolerance)
        vl_tol.addLayout(fl_tol)

        lbl_tol_info = QLabel(
            "💡 Şelale (akış) ve Dinamik Notasyon / Parça Çalışması modlarında, notanın vuruş çizgisine varmadan önce veya sonra basıldığında doğru sayılacağı zamanlama tolerans penceresini belirler."
        )
        lbl_tol_info.setStyleSheet("color: #a0a0b0; font-size: 11px;")
        lbl_tol_info.setWordWrap(True)
        vl_tol.addWidget(lbl_tol_info)
        right_vl.addWidget(grp_tol)

        grp_backup = QGroupBox("📦 Veri Yedekleme ve Profil Yönetimi (Diğerleri)")
        vl_backup = QVBoxLayout(grp_backup)
        lbl_bk_info = QLabel(
            "Tüm profillerinizi, kütüphanedeki parçalarınızı, MIDI kayıtlarınızı ve stüdyo ayarlarınızı tek bir .zip arşivi olarak dışa aktarabilir veya geri yükleyebilirsiniz."
        )
        lbl_bk_info.setStyleSheet("color: #a0a0b0; font-size: 11px;")
        lbl_bk_info.setWordWrap(True)
        vl_backup.addWidget(lbl_bk_info)

        hl_backup = QHBoxLayout()
        btn_export_zip = QPushButton("📤 Dışa Aktar (.zip)")
        btn_export_zip.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        btn_export_zip.setToolTip("Tüm profillerinizi, parçalarınızı, kayıtlarınızı ve ayarlarınızı tek bir .zip dosyasında yedekler")
        btn_export_zip.setStyleSheet("background-color: #2a9d8f; color: white; font-weight: bold; padding: 6px 14px;")
        btn_export_zip.clicked.connect(self.export_zip_requested.emit)

        btn_import_zip = QPushButton("📥 İçe Aktar (.zip)")
        btn_import_zip.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        btn_import_zip.setToolTip("Daha önce yedeklediğiniz .zip arşivindeki tüm verileri geri yükler")
        btn_import_zip.setStyleSheet("background-color: #0077b6; color: white; font-weight: bold; padding: 6px 14px;")
        btn_import_zip.clicked.connect(self.import_zip_requested.emit)

        hl_backup.addWidget(btn_export_zip)
        hl_backup.addWidget(btn_import_zip)
        vl_backup.addLayout(hl_backup)
        right_vl.addWidget(grp_backup)

        right_vl.addStretch()
        right_scroll.setWidget(right_w)
        return right_scroll
