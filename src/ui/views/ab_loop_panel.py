"""A-B loop and speed trainer control group box for the classic education view."""

from typing import Callable

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLineEdit,
    QPushButton,
    QSpinBox,
    QWidget,
)


from src.utils.i18n import t


class ABLoopPanelWidget(QGroupBox):
    """A-B loop profile selection, A/B step controls, and speed trainer group."""

    ab_profile_selected = pyqtSignal()
    ab_profile_save_requested = pyqtSignal()
    ab_profile_delete_requested = pyqtSignal()
    ab_controls_changed = pyqtSignal()

    def __init__(self, current_step_provider: Callable[[], int], parent: QWidget = None) -> None:
        super().__init__("🔁 A-B Loop", parent)
        self._current_step_provider = current_step_provider

        fl_ab = QFormLayout(self)
        fl_ab.setContentsMargins(6, 4, 6, 4)
        fl_ab.setVerticalSpacing(3)

        hl_ab_prof = QHBoxLayout()
        self.cmb_edu_ab_profile = QComboBox()
        self.cmb_edu_ab_profile.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.cmb_edu_ab_profile.activated.connect(lambda _: self.ab_profile_selected.emit())

        self.inp_edu_ab_prof_name = QLineEdit()
        self.inp_edu_ab_prof_name.setPlaceholderText("Section...")
        self.inp_edu_ab_prof_name.setMaximumWidth(70)
        self.inp_edu_ab_prof_name.setFocusPolicy(Qt.FocusPolicy.ClickFocus)

        btn_edu_save_ab = QPushButton("💾")
        btn_edu_save_ab.setFixedWidth(28)
        btn_edu_save_ab.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        btn_edu_save_ab.clicked.connect(self.ab_profile_save_requested.emit)

        btn_edu_del_ab = QPushButton("🗑️")
        btn_edu_del_ab.setFixedWidth(28)
        btn_edu_del_ab.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        btn_edu_del_ab.clicked.connect(self.ab_profile_delete_requested.emit)

        hl_ab_prof.addWidget(self.cmb_edu_ab_profile, 1)
        hl_ab_prof.addWidget(self.inp_edu_ab_prof_name)
        hl_ab_prof.addWidget(btn_edu_save_ab)
        hl_ab_prof.addWidget(btn_edu_del_ab)
        fl_ab.addRow(hl_ab_prof)

        hl_ab_pts = QHBoxLayout()
        self.chk_edu_ab_loop = QCheckBox("Active")
        self.chk_edu_ab_loop.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.chk_edu_ab_loop.toggled.connect(lambda _: self.ab_controls_changed.emit())

        self.spn_edu_loop_a = QSpinBox()
        self.spn_edu_loop_a.setRange(1, 9999)
        self.spn_edu_loop_a.setValue(1)
        self.spn_edu_loop_a.setPrefix("A:")
        self.spn_edu_loop_a.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        self.spn_edu_loop_a.valueChanged.connect(lambda _: self.ab_controls_changed.emit())

        btn_set_a = QPushButton("[A]")
        btn_set_a.setFixedWidth(26)
        btn_set_a.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        btn_set_a.clicked.connect(lambda: self.spn_edu_loop_a.setValue(max(1, self._current_step_provider() + 1)))

        self.spn_edu_loop_b = QSpinBox()
        self.spn_edu_loop_b.setRange(2, 9999)
        self.spn_edu_loop_b.setValue(16)
        self.spn_edu_loop_b.setPrefix("B:")
        self.spn_edu_loop_b.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        self.spn_edu_loop_b.valueChanged.connect(lambda _: self.ab_controls_changed.emit())

        btn_set_b = QPushButton("[B]")
        btn_set_b.setFixedWidth(26)
        btn_set_b.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        btn_set_b.clicked.connect(
            lambda: self.spn_edu_loop_b.setValue(max(self.spn_edu_loop_a.value() + 1, self._current_step_provider() + 1))
        )

        for w in (self.chk_edu_ab_loop, self.spn_edu_loop_a, btn_set_a, self.spn_edu_loop_b, btn_set_b):
            hl_ab_pts.addWidget(w)
        fl_ab.addRow(hl_ab_pts)

        hl_spd_tr = QHBoxLayout()
        self.chk_edu_speed_trainer = QCheckBox("🚀 +5% Speed Up")
        self.chk_edu_speed_trainer.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.chk_edu_speed_trainer.toggled.connect(lambda _: self.ab_controls_changed.emit())

        self.spn_edu_target_tempo = QSpinBox()
        self.spn_edu_target_tempo.setRange(50, 250)
        self.spn_edu_target_tempo.setSingleStep(5)
        self.spn_edu_target_tempo.setValue(100)
        self.spn_edu_target_tempo.setPrefix("Target: ")
        self.spn_edu_target_tempo.setSuffix(" %")
        self.spn_edu_target_tempo.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        self.spn_edu_target_tempo.valueChanged.connect(lambda _: self.ab_controls_changed.emit())

        hl_spd_tr.addWidget(self.chk_edu_speed_trainer)
        hl_spd_tr.addWidget(self.spn_edu_target_tempo)
        fl_ab.addRow(hl_spd_tr)
        self.retranslate_ui()

    def retranslate_ui(self) -> None:
        """Update labels and placeholders in the A-B loop box for the active language."""
        self.setTitle(t("ab_loop.title"))
        self.inp_edu_ab_prof_name.setPlaceholderText(t("ab_loop.section_placeholder"))
        self.chk_edu_ab_loop.setText(t("common.active"))
        self.chk_edu_speed_trainer.setText(t("ab_loop.speed_trainer"))
        self.spn_edu_target_tempo.setPrefix(t("ab_loop.target_prefix"))
