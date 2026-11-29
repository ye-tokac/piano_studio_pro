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


from src.utils.i18n import t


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
        self.retranslate_ui()

    def _build_pc_velocity_group(self) -> QGroupBox:
        self.grp_pc_vel = QGroupBox()
        self.grp_pc_vel.setMinimumWidth(210)
        vl_pc = QVBoxLayout(self.grp_pc_vel)
        self.tbl_pc_vel = QTableWidget(0, 3)
        self.tbl_pc_vel.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.tbl_pc_vel.itemChanged.connect(self.pc_vel_item_edited.emit)
        vl_pc.addWidget(self.tbl_pc_vel)

        hl_pc_add = QHBoxLayout()
        self.inp_pc_vel_start = QLineEdit()
        self.inp_pc_vel_start.setFocusPolicy(Qt.FocusPolicy.ClickFocus)

        self.inp_pc_vel_end = QLineEdit()
        self.inp_pc_vel_end.setFocusPolicy(Qt.FocusPolicy.ClickFocus)

        self.spn_pc_vel_val = QSpinBox()
        self.spn_pc_vel_val.setRange(1, 127)
        self.spn_pc_vel_val.setValue(100)
        self.spn_pc_vel_val.setFocusPolicy(Qt.FocusPolicy.ClickFocus)

        self.btn_add_pc_vel = QPushButton()
        self.btn_add_pc_vel.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_add_pc_vel.clicked.connect(self.add_pc_vel_requested.emit)

        self.btn_del_pc_vel = QPushButton()
        self.btn_del_pc_vel.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_del_pc_vel.clicked.connect(self.del_pc_vel_requested.emit)

        for w in (self.inp_pc_vel_start, self.inp_pc_vel_end, self.spn_pc_vel_val, self.btn_add_pc_vel, self.btn_del_pc_vel):
            hl_pc_add.addWidget(w)
        vl_pc.addLayout(hl_pc_add)
        return self.grp_pc_vel

    def _build_midi_offset_group(self) -> QGroupBox:
        self.grp_midi_off = QGroupBox()
        self.grp_midi_off.setMinimumWidth(210)
        vl_mo = QVBoxLayout(self.grp_midi_off)
        self.tbl_midi_offsets = QTableWidget(0, 3)
        self.tbl_midi_offsets.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.tbl_midi_offsets.itemChanged.connect(self.midi_offset_item_edited.emit)
        vl_mo.addWidget(self.tbl_midi_offsets)

        hl_mo_add = QHBoxLayout()
        self.inp_midi_vel_start = QLineEdit()
        self.inp_midi_vel_start.setFocusPolicy(Qt.FocusPolicy.ClickFocus)

        self.inp_midi_vel_end = QLineEdit()
        self.inp_midi_vel_end.setFocusPolicy(Qt.FocusPolicy.ClickFocus)

        self.spn_midi_offset = QSpinBox()
        self.spn_midi_offset.setRange(-127, 127)
        self.spn_midi_offset.setValue(0)
        self.spn_midi_offset.setFocusPolicy(Qt.FocusPolicy.ClickFocus)

        self.btn_add_offset = QPushButton()
        self.btn_add_offset.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_add_offset.clicked.connect(self.add_midi_offset_requested.emit)

        self.btn_del_offset = QPushButton()
        self.btn_del_offset.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_del_offset.clicked.connect(self.del_midi_offset_requested.emit)

        for w in (self.inp_midi_vel_start, self.inp_midi_vel_end, self.spn_midi_offset, self.btn_add_offset, self.btn_del_offset):
            hl_mo_add.addWidget(w)
        vl_mo.addLayout(hl_mo_add)
        return self.grp_midi_off

    def _build_custom_map_group(self) -> QGroupBox:
        self.grp_custom_map = QGroupBox()
        self.grp_custom_map.setMinimumWidth(210)
        vl_cm = QVBoxLayout(self.grp_custom_map)
        self.tbl_custom_map = QTableWidget(0, 2)
        self.tbl_custom_map.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.tbl_custom_map.itemChanged.connect(self.custom_map_item_edited.emit)
        vl_cm.addWidget(self.tbl_custom_map)

        hl_cm_add = QHBoxLayout()
        self.btn_pick_custom_key = QPushButton()
        self.btn_pick_custom_key.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_pick_custom_key.clicked.connect(self.pick_custom_key_requested.emit)

        self.inp_custom_spn = QLineEdit()
        self.inp_custom_spn.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        self.inp_custom_spn.returnPressed.connect(self.add_custom_map_requested.emit)

        self.btn_add_cm = QPushButton()
        self.btn_add_cm.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_add_cm.clicked.connect(self.add_custom_map_requested.emit)

        self.btn_del_cm = QPushButton()
        self.btn_del_cm.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_del_cm.clicked.connect(self.del_custom_map_requested.emit)

        for w in (self.btn_pick_custom_key, self.inp_custom_spn, self.btn_add_cm, self.btn_del_cm):
            hl_cm_add.addWidget(w)
        vl_cm.addLayout(hl_cm_add)
        return self.grp_custom_map

    def retranslate_ui(self) -> None:
        """Şiddet ve özel tuş ataması sekmesi metinlerini aktif dile göre günceller."""
        self.grp_pc_vel.setTitle(t("profile_vel.pc_group"))
        self.tbl_pc_vel.setHorizontalHeaderLabels([t("profile_vel.col_start"), t("profile_vel.col_end"), t("profile_vel.col_vel")])
        self.inp_pc_vel_start.setPlaceholderText(t("profile_vel.ph_start"))
        self.inp_pc_vel_end.setPlaceholderText(t("profile_vel.ph_end"))
        self.btn_add_pc_vel.setText(t("common.add"))
        self.btn_del_pc_vel.setText(t("common.delete"))
        self.grp_midi_off.setTitle(t("profile_vel.midi_group"))
        self.tbl_midi_offsets.setHorizontalHeaderLabels([t("profile_vel.col_start"), t("profile_vel.col_end"), t("profile_vel.col_offset")])
        self.inp_midi_vel_start.setPlaceholderText(t("profile_vel.ph_start"))
        self.inp_midi_vel_end.setPlaceholderText(t("profile_vel.ph_end"))
        self.btn_add_offset.setText(t("common.add"))
        self.btn_del_offset.setText(t("common.delete"))
        self.grp_custom_map.setTitle(t("profile_vel.custom_group"))
        self.tbl_custom_map.setHorizontalHeaderLabels([t("profile_vel.col_key"), t("profile_vel.col_notes")])
        if not self.btn_pick_custom_key.text() or self.btn_pick_custom_key.text() in ("Tuş Seç", "Pick Key"):
            self.btn_pick_custom_key.setText(t("profile_vel.pick_key"))
        self.inp_custom_spn.setPlaceholderText(t("profile_vel.ph_notes"))
        self.btn_add_cm.setText(t("common.add"))
        self.btn_del_cm.setText(t("common.delete"))
