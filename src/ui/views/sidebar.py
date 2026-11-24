"""Sol çalışma modu gezinti menüsü (Sidebar)."""

from typing import List

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QButtonGroup,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)


class SidebarView(QFrame):
    """4 ana çalışma alanı arasında geçiş sağlayan sol menü."""

    workspace_selected = pyqtSignal(int)

    def __init__(self, parent: QWidget = None) -> None:
        super().__init__(parent)
        self.setMinimumWidth(145)
        self.setMaximumWidth(280)
        sb_layout = QVBoxLayout(self)
        sb_layout.setContentsMargins(8, 10, 8, 10)
        sb_layout.setSpacing(6)

        hl_sb_head = QHBoxLayout()
        lbl_sb_title = QLabel("🎛️ ÇALIŞMA MODU")
        lbl_sb_title.setStyleSheet("color: #6ab0f3; font-weight: bold; padding-left: 4px; border: none;")
        self.btn_sidebar_pin = QPushButton("📌 Sabitle")
        self.btn_sidebar_pin.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_sidebar_pin.setStyleSheet("font-size: 11px; padding: 2px 6px; font-weight: bold;")
        hl_sb_head.addWidget(lbl_sb_title)
        hl_sb_head.addStretch()
        hl_sb_head.addWidget(self.btn_sidebar_pin)
        sb_layout.addLayout(hl_sb_head)

        self.sidebar_btn_group = QButtonGroup(self)
        self.sidebar_btn_group.setExclusive(True)
        self.sidebar_buttons: List[QPushButton] = []
        items = [
            ("🎹 Serbest Çalım", 0),
            ("🎼 Klasik Eğitim", 1),
            ("🎮 Akış Modu", 2),
            ("🎧 Stüdyo & Ayarlar", 3),
        ]
        for title, idx in items:
            btn = QPushButton(title)
            btn.setCheckable(True)
            btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            if idx == 0:
                btn.setChecked(True)
            self.sidebar_btn_group.addButton(btn, idx)
            sb_layout.addWidget(btn)
            self.sidebar_buttons.append(btn)

        self.sidebar_btn_group.idClicked.connect(self.workspace_selected.emit)
        sb_layout.addStretch()
