"""88-key visual piano widget with education mode, finger numbers, and hold duration bars."""

from typing import Any, Optional

from PyQt6.QtCore import QRectF, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QColor, QFont, QPainter, QPen
from PyQt6.QtWidgets import QWidget

from src.utils.music_theory import NOTE_NAMES, midi_to_spn

WHITE_SEMITONES: set[int] = {0, 2, 4, 5, 7, 9, 11}


class Piano88Widget(QWidget):
    """88-key interactive piano keyboard and education highlighting component."""

    note_clicked = pyqtSignal(int, bool)
    clicked_anywhere = pyqtSignal()

    def __init__(self) -> None:
        super().__init__()
        self.setMinimumHeight(105)
        self.active_notes: dict[int, int] = {}
        self.mouse_note: Optional[int] = None
        self.key_rects: dict[int, tuple[QRectF, bool]] = {}
        self.needs_redraw: bool = False

        self.edu_guide_notes: set[int] = set()
        self.edu_target_notes: set[int] = set()
        self.edu_correct_notes: set[int] = set()
        self.edu_wrong_notes: set[int] = set()
        self.edu_hold_progress: dict[int, float] = {}
        self.edu_finger_hints: dict[int, int] = {}

        self.render_timer: QTimer = QTimer(self)
        self.render_timer.timeout.connect(self._check_redraw)

    def _check_redraw(self) -> None:
        if self.needs_redraw:
            self.needs_redraw = False
            self.update()
        else:
            self.render_timer.stop()

    def request_redraw(self) -> None:
        self.needs_redraw = True
        if not self.render_timer.isActive():
            self.render_timer.start(16)

    def clear_education_highlights(self) -> None:
        self.edu_guide_notes.clear()
        self.edu_target_notes.clear()
        self.edu_correct_notes.clear()
        self.edu_wrong_notes.clear()
        self.edu_hold_progress.clear()
        self.edu_finger_hints.clear()
        self.request_redraw()

    def set_education_highlights(
        self,
        guide: Optional[Any] = None,
        target: Optional[Any] = None,
        correct: Optional[Any] = None,
        wrong: Optional[Any] = None,
        hold_progress: Optional[dict[int, float]] = None,
        fingers: Optional[dict[int, int]] = None,
    ) -> None:
        if guide is not None:
            self.edu_guide_notes = set(guide)
        if target is not None:
            self.edu_target_notes = set(target)
        if correct is not None:
            self.edu_correct_notes = set(correct)
        if wrong is not None:
            self.edu_wrong_notes = set(wrong)
        if hold_progress is not None:
            self.edu_hold_progress = dict(hold_progress)
        if fingers is not None:
            self.edu_finger_hints = dict(fingers)
        self.request_redraw()

    def set_note_state(self, note: int, velocity: int, active: bool) -> None:
        if active:
            self.active_notes[note] = velocity
        else:
            self.active_notes.pop(note, None)
        self.request_redraw()

    def _resolve_key_color_and_pen(self, midi_note: int, is_black: bool) -> tuple[QColor, QPen]:
        """Returns the fill color and border pen based on the key's active and education state."""
        border_pen = QPen(QColor(10, 10, 10) if is_black else QColor(40, 40, 40), 1)
        if midi_note in self.edu_wrong_notes:
            return QColor(239, 71, 111), border_pen
        if midi_note in self.edu_correct_notes and midi_note in self.active_notes:
            return QColor(6, 214, 160), border_pen
        if midi_note in self.edu_target_notes:
            if is_black:
                return QColor(245, 158, 11), QPen(QColor(255, 230, 150), 2)
            return QColor(255, 209, 102), QPen(QColor(217, 119, 6), 2)
        if midi_note in self.active_notes:
            vel = self.active_notes[midi_note]
            if is_black:
                return QColor(255, max(50, 200 - vel), 50), border_pen
            return QColor(50, min(255, 120 + vel), 255), border_pen
        if midi_note in self.edu_correct_notes:
            return (QColor(25, 135, 100) if is_black else QColor(168, 240, 216)), border_pen
        if midi_note in self.edu_guide_notes:
            return (QColor(65, 85, 155) if is_black else QColor(195, 215, 255)), border_pen
        return (QColor(25, 25, 30) if is_black else QColor(245, 245, 245)), border_pen

    def _draw_key_overlays(
        self, painter: QPainter, midi_note: int, rect: QRectF, is_black: bool,
        font_normal: QFont, font_bold: QFont,
    ) -> None:
        """Draws the hold duration fill bar, finger badge, and note name label on a key."""
        prog = self.edu_hold_progress.get(midi_note, 0.0)
        if prog > 0.0 and midi_note not in self.edu_wrong_notes:
            pad = 1.0 if is_black else 1.5
            min_h = 3.0 if is_black else 4.0
            fill_h = max(min_h, (rect.height() - min_h) * min(1.0, prog))
            fill_rect = QRectF(rect.left() + pad, rect.bottom() - (pad + 0.5) - fill_h, rect.width() - 2 * pad, fill_h)
            painter.setBrush(QColor(6, 214, 160, 230 if is_black else 215))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawRoundedRect(fill_rect, 2, 2)

        f_hint = self.edu_finger_hints.get(midi_note)
        if f_hint:
            b_sz = 13.0 if is_black else 15.0
            b_off = 31.0 if is_black else 36.0
            badge_r = QRectF(rect.center().x() - b_sz * 0.5, rect.bottom() - b_off, b_sz, b_sz)
            if is_black:
                b_col = QColor(239, 71, 111) if midi_note in self.edu_target_notes else QColor(0, 119, 182)
            else:
                b_col = QColor(217, 119, 6) if midi_note in self.edu_target_notes else QColor(29, 53, 87)
            painter.setBrush(b_col)
            painter.setPen(QPen(QColor(255, 255, 255), 1.0))
            painter.drawEllipse(badge_r)
            painter.setPen(QColor(255, 255, 255))
            painter.setFont(font_bold)
            painter.drawText(badge_r, Qt.AlignmentFlag.AlignCenter, str(f_hint))

        is_edu = midi_note in self.edu_target_notes or midi_note in self.edu_guide_notes or midi_note in self.edu_correct_notes
        if not is_black and (midi_note % 12 == 0 or midi_note == 21 or is_edu):
            painter.setPen(QColor(15, 15, 15) if is_edu else QColor(90, 90, 90))
            painter.setFont(font_bold if (midi_note == 60 or midi_note in self.edu_target_notes) else font_normal)
            painter.drawText(rect.adjusted(0, 0, 0, -6), Qt.AlignmentFlag.AlignBottom | Qt.AlignmentFlag.AlignHCenter, midi_to_spn(midi_note))
        elif is_black and (midi_note in self.edu_target_notes or midi_note in self.edu_guide_notes):
            painter.setPen(QColor(255, 255, 255))
            painter.setFont(font_normal)
            painter.drawText(rect.adjusted(0, 0, 0, -4), Qt.AlignmentFlag.AlignBottom | Qt.AlignmentFlag.AlignHCenter, NOTE_NAMES[midi_note % 12])

    def paintEvent(self, _event: Any) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        w_width, b_width, b_height = w / 52.0, (w / 52.0) * 0.64, h * 0.62
        self.key_rects.clear()

        w_idx = 0
        white_positions: dict[int, float] = {}
        font_normal = QFont("Sans", 7, QFont.Weight.Normal)
        font_bold = QFont("Sans", 7, QFont.Weight.Bold)

        for midi_note in range(21, 109):
            if (midi_note % 12) in WHITE_SEMITONES:
                x = w_idx * w_width
                rect = QRectF(x, 0, w_width - 1, h - 2)
                self.key_rects[midi_note] = (rect, False)
                white_positions[midi_note] = x
                col, pen = self._resolve_key_color_and_pen(midi_note, is_black=False)
                painter.setBrush(col)
                painter.setPen(pen)
                painter.drawRoundedRect(rect, 3, 3)
                self._draw_key_overlays(painter, midi_note, rect, False, font_normal, font_bold)
                w_idx += 1

        for midi_note in range(21, 109):
            if (midi_note % 12) not in WHITE_SEMITONES:
                x = white_positions.get(midi_note - 1, 0.0) + w_width - (b_width / 2.0)
                rect = QRectF(x, 0, b_width, b_height)
                self.key_rects[midi_note] = (rect, True)
                col, pen = self._resolve_key_color_and_pen(midi_note, is_black=True)
                painter.setBrush(col)
                painter.setPen(pen)
                painter.drawRoundedRect(rect, 2, 2)
                self._draw_key_overlays(painter, midi_note, rect, True, font_normal, font_bold)

    def mousePressEvent(self, event: Any) -> None:
        self.clicked_anywhere.emit()
        pos = event.position()
        for pass_black in (True, False):
            for note, (rect, is_black) in self.key_rects.items():
                if is_black == pass_black and rect.contains(pos):
                    self.mouse_note = note
                    self.note_clicked.emit(note, True)
                    return

    def mouseReleaseEvent(self, _event: Any) -> None:
        if self.mouse_note is not None:
            self.note_clicked.emit(self.mouse_note, False)
            self.mouse_note = None
