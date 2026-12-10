"""
Pictures for the controllers (our own simple line drawings):
- PadPicture: an outline of a gamepad that lights up what is pressed (buttons, bumpers and
  D-pad light up, triggers fill, sticks show where they are pushed). Or the four arrow keys.
- StickCircle: one stick's position on a circle with cross-hairs.
Used on the controller cards (live only between matches) and in View > Controller test.
"""

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QWidget

LINE = QColor("#a8b0b9")        # light grey outlines
LIT = QColor("#ff9f1a")         # pressed
BG = QColor("#ffffff")


class PadPicture(QWidget):
    """kind: 'pad' or 'keyboard'. set_state(pad dict or None, arrows, live)."""

    W, H = 150, 100

    def __init__(self, kind="pad", scale=1.0):
        super().__init__()
        self.kind, self.scale = kind, scale
        self.pad, self.arrows, self.live = None, set(), False
        self.setFixedSize(int(self.W * scale), int(self.H * scale))

    def set_state(self, pad=None, arrows=None, live=True):
        arrows = set(arrows or ())
        if pad != self.pad or arrows != self.arrows or live != self.live:
            self.pad, self.arrows, self.live = pad, arrows, live
            self.update()

    def _on(self, name):
        return bool(self.live and self.pad and self.pad.get(name))

    def _val(self, name):
        return float(self.pad.get(name, 0.0)) if (self.live and self.pad) else 0.0

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.scale(self.scale, self.scale)
        if not self.live:
            p.setOpacity(0.45)
        (self._keyboard if self.kind == "keyboard" else self._pad)(p)
        p.end()

    def _pen(self, p, width=1.6):
        p.setPen(QPen(LINE, width))

    def _shape(self, p, lit, draw):
        """Draw an outline, filled orange when lit."""
        self._pen(p)
        p.setBrush(LIT if lit else Qt.NoBrush)
        draw()

    def _pad(self, p):
        # triggers (fill from the bottom as they are pulled) and bumpers
        for x, trig, bump in ((34, "left_trigger", "left_bumper"), (100, "right_trigger", "right_bumper")):
            r = QRectF(x, 2, 16, 9)
            v = self._val(trig)
            if v > 0:
                p.setPen(Qt.NoPen)
                p.setBrush(LIT)
                p.drawRoundedRect(QRectF(r.x(), r.bottom() - r.height() * v, r.width(), r.height() * v), 3, 3)
            self._pen(p)
            p.setBrush(Qt.NoBrush)
            p.drawRoundedRect(r, 3, 3)
            self._shape(p, self._on(bump), lambda x=x: p.drawRoundedRect(QRectF(x - 4, 14, 24, 5), 2.5, 2.5))
        # body outline: wide top, two grips
        body = QPainterPath()
        body.moveTo(30, 22)
        body.cubicTo(55, 19, 95, 19, 120, 22)
        body.cubicTo(140, 25, 146, 50, 146, 72)
        body.cubicTo(146, 92, 128, 99, 118, 92)
        body.cubicTo(108, 84, 102, 72, 92, 72)
        body.lineTo(58, 72)
        body.cubicTo(48, 72, 42, 84, 32, 92)
        body.cubicTo(22, 99, 4, 92, 4, 72)
        body.cubicTo(4, 50, 10, 25, 30, 22)
        self._pen(p, 1.8)
        p.setBrush(Qt.NoBrush)
        p.drawPath(body)
        # left stick (top left), D-pad (bottom left), right stick (bottom right), A B X Y (top right)
        self._stick(p, QPointF(36, 42), "left_x", "left_y", "left_stick")
        self._stick(p, QPointF(96, 60), "right_x", "right_y", "right_stick")
        c = QPointF(56, 60)
        self._pen(p)
        p.setBrush(Qt.NoBrush)
        p.drawEllipse(c, 11, 11)
        for name, dx, dy in (("dpad_up", 0, -5), ("dpad_down", 0, 5), ("dpad_left", -5, 0), ("dpad_right", 5, 0)):
            self._shape(p, self._on(name), lambda dx=dx, dy=dy: p.drawRect(QRectF(c.x() + dx - 2.6, c.y() + dy - 2.6, 5.2, 5.2)))
        c = QPointF(114, 42)
        self._pen(p)
        p.drawEllipse(c, 13, 13)
        for name, dx, dy in (("y", 0, -7), ("a", 0, 7), ("x", -7, 0), ("b", 7, 0)):
            self._shape(p, self._on(name), lambda dx=dx, dy=dy: p.drawEllipse(QPointF(c.x() + dx, c.y() + dy), 3.4, 3.4))
        # back, (home), start
        self._shape(p, self._on("back"), lambda: p.drawRoundedRect(QRectF(60, 36, 8, 5), 2.5, 2.5))
        self._pen(p)
        p.setBrush(Qt.NoBrush)
        p.drawEllipse(QPointF(75, 47), 4, 4)
        self._shape(p, self._on("start"), lambda: p.drawRoundedRect(QRectF(82, 36, 8, 5), 2.5, 2.5))

    def _stick(self, p, c, xn, yn, click):
        x, y = self._val(xn), self._val(yn)
        self._pen(p)
        p.setBrush(Qt.NoBrush)
        p.drawEllipse(c, 12, 12)                                # the stick's well
        cap = QPointF(c.x() + 5 * x, c.y() - 5 * y)            # + y = pushed forward = up
        moved = abs(x) > 0 or abs(y) > 0
        self._pen(p)
        p.setBrush(LIT if self._on(click) else (QColor("#ffd9a8") if moved else Qt.NoBrush))
        p.drawEllipse(cap, 7.5, 7.5)                           # the stick's top

    def _keyboard(self, p):
        keys = {"Up": (59, 16), "Left": (22, 54), "Down": (59, 54), "Right": (96, 54)}
        arrows = {"Up": "↑", "Down": "↓", "Left": "←", "Right": "→"}
        p.setFont(QFont("Segoe UI", 12, QFont.Bold))
        for name, (x, y) in keys.items():
            r = QRectF(x, y, 32, 32)
            self._shape(p, self.live and name in self.arrows, lambda r=r: p.drawRoundedRect(r, 5, 5))
            p.setPen(QColor("#555"))
            p.drawText(r, Qt.AlignCenter, arrows[name])


class StickCircle(QWidget):
    """One stick: a circle with cross-hairs and a dot where the stick is."""

    def __init__(self, size=110):
        super().__init__()
        self.x = self.y = 0.0
        self.setFixedSize(size, size)

    def set_xy(self, x, y):
        if (x, y) != (self.x, self.y):
            self.x, self.y = x, y
            self.update()

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        s = self.width()
        c, r = QPointF(s / 2, s / 2), s / 2 - 3
        p.setPen(QPen(QColor("#c7cdd3"), 1.2))
        p.drawEllipse(c, r, r)
        p.drawLine(QPointF(c.x() - r, c.y()), QPointF(c.x() + r, c.y()))
        p.drawLine(QPointF(c.x(), c.y() - r), QPointF(c.x(), c.y() + r))
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#1f2d3d"))
        p.drawEllipse(QPointF(c.x() + self.x * r, c.y() - self.y * r), 4, 4)
        p.end()
