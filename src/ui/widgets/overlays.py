"""Loading overlay (AsyncLoadingOverlay), startup splash screen, and dockable slide panel (DockableSlidePanel)."""

from typing import Any, Callable, Optional

from PyQt6.QtCore import QEasingCurve, QObject, QPoint, QPropertyAnimation, Qt, QTimer
from PyQt6.QtGui import QColor, QFont, QPainter
from PyQt6.QtWidgets import QApplication, QFrame, QLabel, QProgressBar, QVBoxLayout, QWidget

from src.utils.i18n import t
from src.utils.logger import logger

_PROGRESS_BAR_STYLE: str = (
    "QProgressBar { background-color: #121218; border: 1px solid #3a3a4c; border-radius: 4px; }"
    "QProgressBar::chunk { background-color: qlineargradient(x1:0, y1:0, x2:1, y2:0,"
    " stop:0 #0077b6, stop:0.5 #48cae4, stop:1 #06d6a0); border-radius: 4px; }"
)


class AsyncLoadingOverlay(QWidget):
    """Loading overlay shown while MusicXML, MXL, and MIDI files are parsed in the background."""

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, False)
        main_vl = QVBoxLayout(self)
        main_vl.setAlignment(Qt.AlignmentFlag.AlignCenter)

        card = QFrame()
        card.setStyleSheet("QFrame { background-color: #1a1a24; border: 2px solid #48cae4; border-radius: 12px; }")
        card.setMinimumSize(420, 165)
        card_vl = QVBoxLayout(card)
        card_vl.setContentsMargins(26, 22, 26, 22)
        card_vl.setSpacing(10)
        card_vl.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.lbl_title = QLabel(t("chrome.loading_title"))
        self.lbl_title.setFont(QFont("Sans", 12, QFont.Weight.Bold))
        self.lbl_title.setStyleSheet("color: #48cae4; border: none; background: transparent;")
        self.lbl_title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        card_vl.addWidget(self.lbl_title)

        self.pbar = QProgressBar()
        self.pbar.setRange(0, 0)
        self.pbar.setFixedHeight(8)
        self.pbar.setTextVisible(False)
        self.pbar.setStyleSheet(_PROGRESS_BAR_STYLE)
        card_vl.addWidget(self.pbar)

        self.lbl_subtitle = QLabel(t("chrome.loading_sub"))
        self.lbl_subtitle.setFont(QFont("Sans", 8))
        self.lbl_subtitle.setStyleSheet("color: #b0b0c4; border: none; background: transparent;")
        self.lbl_subtitle.setAlignment(Qt.AlignmentFlag.AlignCenter)
        card_vl.addWidget(self.lbl_subtitle)
        main_vl.addWidget(card)
        self.hide()

    def paintEvent(self, _event: Any) -> None:
        QPainter(self).fillRect(self.rect(), QColor(14, 14, 20, 195))

    def show_loading(self, title: str = "", subtitle: str = "") -> None:
        self.lbl_title.setText(title or t("chrome.loading_title"))
        self.lbl_subtitle.setText(subtitle or t("chrome.loading_sub"))
        if parent_w := self.parentWidget():
            self.setGeometry(0, 0, parent_w.width(), parent_w.height())
            self.raise_()
        self.show()
        QApplication.processEvents()

    def hide_loading(self) -> None:
        self.hide()


class StudioStartupSplashScreen(QWidget):
    """Piano studio startup loading splash screen."""

    def __init__(self) -> None:
        super().__init__()
        self.setWindowFlags(Qt.WindowType.Window | Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setFixedSize(560, 310)
        if screen := QApplication.primaryScreen():
            geom = screen.geometry()
            self.move((geom.width() - 560) // 2, (geom.height() - 310) // 2)
        self._build_splash_ui()

    def _build_splash_ui(self) -> None:
        main_vl = QVBoxLayout(self)
        main_vl.setContentsMargins(10, 10, 10, 10)
        card = QFrame(self)
        card.setObjectName("splashCard")
        card.setStyleSheet("#splashCard { background-color: #151520; border: 2px solid #00b4d8; border-radius: 14px; }")
        card_vl = QVBoxLayout(card)
        card_vl.setContentsMargins(34, 30, 34, 28)
        card_vl.setSpacing(10)

        lbl_brand = QLabel("🎹 PIANO STUDIO PRO")
        lbl_brand.setFont(QFont("Sans", 15, QFont.Weight.Bold))
        lbl_brand.setStyleSheet("color: #48cae4; letter-spacing: 1.5px;")
        card_vl.addWidget(lbl_brand)

        lbl_sub = QLabel(t("chrome.splash_sub"))
        lbl_sub.setFont(QFont("Sans", 9))
        lbl_sub.setStyleSheet("color: #90e0ef;")
        card_vl.addWidget(lbl_sub)
        card_vl.addSpacing(12)

        self.pbar = QProgressBar()
        self.pbar.setRange(0, 100)
        self.pbar.setValue(10)
        self.pbar.setFixedHeight(10)
        self.pbar.setTextVisible(False)
        self.pbar.setStyleSheet(_PROGRESS_BAR_STYLE)
        card_vl.addWidget(self.pbar)

        self.lbl_status = QLabel(t("chrome.splash_init"))
        self.lbl_status.setFont(QFont("Sans", 9))
        self.lbl_status.setStyleSheet("color: #b8b8cc; font-weight: bold;")
        card_vl.addWidget(self.lbl_status)
        card_vl.addStretch()
        main_vl.addWidget(card)

    def set_progress(self, val: int, message: str = "") -> None:
        self.pbar.setValue(int(val))
        if message:
            self.lbl_status.setText(f"{message} ({int(val)}%)")
        QApplication.processEvents()

    def finish(self, win: Optional[QWidget]) -> None:
        def _close_splash() -> None:
            self.close()
            if win is not None:
                win.raise_()
                win.activateWindow()

        QTimer.singleShot(120, _close_splash)


class DockableSlidePanel(QObject):
    """Panel controller providing hide, pin, and slide-out behavior in normal and fullscreen modes."""

    def __init__(
        self, target_widget: QWidget, dock_container: Any, dock_type: str, dock_index: int,
        overlay_parent: QWidget, orientation: str, pin_button: Any,
        initial_pinned: bool = True, hide_pin_in_normal_mode: bool = True,
    ) -> None:
        super().__init__()
        self.target_widget, self.dock_container = target_widget, dock_container
        self.dock_type, self.dock_index = dock_type, dock_index
        self.overlay_parent, self.orientation, self.pin_button = overlay_parent, orientation, pin_button
        self.is_pinned, self.is_open, self.in_fullscreen = initial_pinned, False, False
        self.hide_pin_in_normal_mode = hide_pin_in_normal_mode

        self.overlay_frame = QFrame(overlay_parent)
        self.overlay_frame.setStyleSheet("QFrame { background-color: rgba(20, 20, 28, 0.98); border: 2px solid #48cae4; border-radius: 8px; }")
        self.overlay_vl = QVBoxLayout(self.overlay_frame)
        self.overlay_vl.setContentsMargins(6, 6, 6, 6)
        self.overlay_vl.setSpacing(4)
        self.overlay_frame.hide()

        self.anim = QPropertyAnimation(self.overlay_frame, b"pos")
        self.anim.setDuration(170)
        self.anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.anim.finished.connect(self._on_anim_finished)

        self.hide_timer = QTimer(self)
        self.hide_timer.setSingleShot(True)
        self.hide_timer.setInterval(320)
        self.hide_timer.timeout.connect(self.slide_out)
        self.on_pin_changed: Optional[Callable[[bool], None]] = None
        self.pin_button.clicked.connect(self.toggle_pinned)
        self.set_pinned(bool(self.is_pinned))

    def toggle_pinned(self) -> None:
        self.set_pinned(not self.is_pinned)

    def update_pin_button_text(self) -> None:
        if self.is_pinned:
            txt = t("common.hide_top") if self.orientation == "top" else t("common.hide_left")
            self.pin_button.setText(t("common.unpin") if self.in_fullscreen else txt)
        else:
            self.pin_button.setText(t("common.pin"))

    def _dock_into_container(self) -> None:
        if self.dock_type == "splitter":
            self.dock_container.insertWidget(self.dock_index, self.target_widget)
            target_w = max(310, getattr(self.target_widget, "minimumWidth", lambda: 310)())
            max_w = getattr(self.target_widget, "maximumWidth", lambda: 2000)()
            if max_w < 2000:
                target_w = min(target_w, max_w)
            tot_w = max(1000, sum(self.dock_container.sizes()) or self.dock_container.width())
            rem_w = max(200, tot_w - target_w)
            self.dock_container.setSizes([target_w, rem_w] if self.dock_index == 0 else [rem_w, target_w])
        elif self.dock_type == "layout":
            self.dock_container.insertWidget(self.dock_index, self.target_widget)

    def set_pinned(self, pinned: bool) -> None:
        self.is_pinned = pinned
        self.hide_timer.stop()
        self.anim.stop()
        self.overlay_frame.hide()
        self.is_open = False
        if pinned:
            self._dock_into_container()
            self.target_widget.setVisible(True)
            self.update_pin_button_text()
            self.pin_button.setVisible(self.in_fullscreen or not self.hide_pin_in_normal_mode)
        else:
            self.overlay_vl.addWidget(self.target_widget)
            self.target_widget.setVisible(True)
            self.update_pin_button_text()
            self.pin_button.setVisible(True)

        if not self.in_fullscreen and callable(self.on_pin_changed):
            try:
                self.on_pin_changed(pinned)
            except Exception as exc:
                logger.info(f"Panel pin callback warning: {exc}")

    def slide_in(self) -> None:
        if self.is_pinned or self.is_open:
            return
        self.hide_timer.stop()
        self.is_open = True
        self.overlay_frame.show()
        self.overlay_frame.raise_()
        p = self.overlay_parent
        w = max(260, min(420, self.target_widget.sizeHint().width())) if self.orientation == "left" else p.width()
        h = p.height() if self.orientation == "left" else max(42, self.target_widget.sizeHint().height() + 10)
        self.overlay_frame.resize(w, h)
        self.anim.stop()
        self.anim.setStartValue(QPoint(-w, 0) if self.orientation == "left" else QPoint(0, -h))
        self.anim.setEndValue(QPoint(0, 0))
        self.anim.start()

    def slide_out(self) -> None:
        if self.is_pinned or not self.is_open or QApplication.activePopupWidget() is not None:
            return
        self.hide_timer.stop()
        self.is_open = False
        w, h = self.overlay_frame.width(), self.overlay_frame.height()
        self.anim.stop()
        self.anim.setStartValue(self.overlay_frame.pos())
        self.anim.setEndValue(QPoint(-w, 0) if self.orientation == "left" else QPoint(0, -h))
        self.anim.start()

    def _on_anim_finished(self) -> None:
        if not self.is_open and not self.is_pinned:
            self.overlay_frame.hide()

    def start_hide_timer(self) -> None:
        if QApplication.activePopupWidget() is None and self.is_open and not self.hide_timer.isActive():
            self.hide_timer.start()

    def cancel_hide_timer(self) -> None:
        if self.hide_timer.isActive():
            self.hide_timer.stop()
