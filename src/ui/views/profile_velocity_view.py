"""Şiddet (Velocity) kuralları ve profile özel tuş/akor ataması sekme görünümü."""

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLineEdit,
    QPushButton,
    QSpinBox,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)


class ProfileVelocityView(QWidget):
    """PC sabit şiddet, MIDI ek şiddet ve özel tuş/akor tablolarını barındıran görünüm."""

    pc_vel_item_edited = pyqtSignal(QTableWidgetItem)
    add_pc_vel_requested = pyqtSignal()
    del_pc_vel_requested = pyqtSignal()
    midi_offset_item_edited = pyqtSignal(QTableWidgetItem)
    add_midi_offset_requested = pyqtSignal()
    del_midi_offset_requested = pyqtSignal()
    custom_map_item_edited = pyqtSignal(QTableWidgetItem)
    pick_custom_key_requested = pyqtSignal()
    add_custom_map_requested = pyqtSignal()
    del_custom_map_requested = pyqtSignal()

    def __init__(self, parent: QWidget = None) -> None:
        super().__init__(parent)
        tab_layout = QVBoxLayout(self)
        tab_layout.setContentsMargins(4, 4, 4, 4)

        vel_splitter = QSplitter(Qt.Orientation.Horizontal)
        vel_splitter.setChildrenCollapsible(False)

        vel_splitter.addWidget(self._build_pc_velocity_group())
        vel_splitter.addWidget(self._build_midi_offset_group())
        vel_splitter.addWidget(self._build_custom_map_group())
        vel_splitter.setStretchFactor(0, 1)
        vel_splitter.setStretchFactor(1, 1)
        vel_splitter.setStretchFactor(2, 1)
        tab_layout.addWidget(vel_splitter)

    def _build_pc_velocity_group(self) -> QGroupBox:
        grp_pc_vel = QGroupBox("1. PC Klavye Sabit Şiddet Ataması")
        grp_pc_vel.setMinimumWidth(210)
        vl_pc = QVBoxLayout(grp_pc_vel)
        self.tbl_pc_vel = QTableWidget(0, 3)
        self.tbl_pc_vel.setHorizontalHeaderLabels(["Başlangıç/Tekil", "Bitiş (Boş=Tek)", "Şiddet (1-127)"])
        self.tbl_pc_vel.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.tbl_pc_vel.itemChanged.connect(self.pc_vel_item_edited.emit)
        vl_pc.addWidget(self.tbl_pc_vel)

        hl_pc_add = QHBoxLayout()
        self.inp_pc_vel_start = QLineEdit()
        self.inp_pc_vel_start.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        self.inp_pc_vel_start.setPlaceholderText("Başlangıç (C4)")

        self.inp_pc_vel_end = QLineEdit()
        self.inp_pc_vel_end.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        self.inp_pc_vel_end.setPlaceholderText("Bitiş (Boş=Tek)")

        self.spn_pc_vel_val = QSpinBox()
        self.spn_pc_vel_val.setRange(1, 127)
        self.spn_pc_vel_val.setValue(100)
        self.spn_pc_vel_val.setFocusPolicy(Qt.FocusPolicy.ClickFocus)

        btn_add_pc_vel = QPushButton("Ekle")
        btn_add_pc_vel.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        btn_add_pc_vel.clicked.connect(self.add_pc_vel_requested.emit)

        btn_del_pc_vel = QPushButton("Sil")
        btn_del_pc_vel.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        btn_del_pc_vel.clicked.connect(self.del_pc_vel_requested.emit)

        for w in (self.inp_pc_vel_start, self.inp_pc_vel_end, self.spn_pc_vel_val, btn_add_pc_vel, btn_del_pc_vel):
            hl_pc_add.addWidget(w)
        vl_pc.addLayout(hl_pc_add)
        return grp_pc_vel

    def _build_midi_offset_group(self) -> QGroupBox:
        grp_midi_off = QGroupBox("2. MIDI Cihazı Ek Şiddet (+/-) Ataması")
        grp_midi_off.setMinimumWidth(210)
        vl_mo = QVBoxLayout(grp_midi_off)
        self.tbl_midi_offsets = QTableWidget(0, 3)
        self.tbl_midi_offsets.setHorizontalHeaderLabels(["Başlangıç/Tekil", "Bitiş (Boş=Tek)", "Ek Şiddet (+/-)"])
        self.tbl_midi_offsets.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.tbl_midi_offsets.itemChanged.connect(self.midi_offset_item_edited.emit)
        vl_mo.addWidget(self.tbl_midi_offsets)

        hl_mo_add = QHBoxLayout()
        self.inp_midi_vel_start = QLineEdit()
        self.inp_midi_vel_start.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        self.inp_midi_vel_start.setPlaceholderText("Başlangıç (C4)")

        self.inp_midi_vel_end = QLineEdit()
        self.inp_midi_vel_end.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        self.inp_midi_vel_end.setPlaceholderText("Bitiş (Boş=Tek)")

        self.spn_midi_offset = QSpinBox()
        self.spn_midi_offset.setRange(-127, 127)
        self.spn_midi_offset.setValue(0)
        self.spn_midi_offset.setFocusPolicy(Qt.FocusPolicy.ClickFocus)

        btn_add_offset = QPushButton("Ekle")
        btn_add_offset.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        btn_add_offset.clicked.connect(self.add_midi_offset_requested.emit)

        btn_del_offset = QPushButton("Sil")
        btn_del_offset.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        btn_del_offset.clicked.connect(self.del_midi_offset_requested.emit)

        for w in (self.inp_midi_vel_start, self.inp_midi_vel_end, self.spn_midi_offset, btn_add_offset, btn_del_offset):
            hl_mo_add.addWidget(w)
        vl_mo.addLayout(hl_mo_add)
        return grp_midi_off

    def _build_custom_map_group(self) -> QGroupBox:
        grp_custom_map = QGroupBox("3. Profile Özel Tuş / Akor Ataması")
        grp_custom_map.setMinimumWidth(210)
        vl_cm = QVBoxLayout(grp_custom_map)
        self.tbl_custom_map = QTableWidget(0, 2)
        self.tbl_custom_map.setHorizontalHeaderLabels(["Klavye Tuşu", "Notalar (SPN - Virgülle)"])
        self.tbl_custom_map.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.tbl_custom_map.itemChanged.connect(self.custom_map_item_edited.emit)
        vl_cm.addWidget(self.tbl_custom_map)

        hl_cm_add = QHBoxLayout()
        self.btn_pick_custom_key = QPushButton("Tuş Seç")
        self.btn_pick_custom_key.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_pick_custom_key.clicked.connect(self.pick_custom_key_requested.emit)

        self.inp_custom_spn = QLineEdit()
        self.inp_custom_spn.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        self.inp_custom_spn.setPlaceholderText("Örn: C4, E4, G4")
        self.inp_custom_spn.returnPressed.connect(self.add_custom_map_requested.emit)

        btn_add_cm = QPushButton("Ekle")
        btn_add_cm.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        btn_add_cm.clicked.connect(self.add_custom_map_requested.emit)

        btn_del_cm = QPushButton("Sil")
        btn_del_cm.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        btn_del_cm.clicked.connect(self.del_custom_map_requested.emit)

        for w in (self.btn_pick_custom_key, self.inp_custom_spn, btn_add_cm, btn_del_cm):
            hl_cm_add.addWidget(w)
        vl_cm.addLayout(hl_cm_add)
        return grp_custom_map
