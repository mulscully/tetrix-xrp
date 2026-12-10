"""
Two small gauges for a connected robot's card:
- connection health: 4 bars (how many controller updates get through, and whether the
  robot is still answering)
- battery: an outline of a battery that fills, with the voltage under it
"""

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import QWidget

GREEN, YELLOW, RED, GREY = QColor("#2e9e48"), QColor("#e0a800"), QColor("#d03030"), QColor("#c7cdd3")


def level_color(fraction):
    return GREEN if fraction >= 0.5 else (YELLOW if fraction >= 0.2 else RED)


class RobotMeters(QWidget):
    def __init__(self):
        super().__init__()
        self.bars = None          # 0..4, or None = not connected
        self.volts = None         # battery volts, or None = not known yet
        self.fraction = None      # 0..1 for the battery fill, or None
        self.switch_off = False   # robot says its power switch is off
        self.setFixedSize(108, 40)

    supply = False                # True: TETRIX robot, the reading is the XRP's supply (not the battery)

    def set_state(self, bars, volts, fraction, switch_off=False, supply=False):
        new = (bars, None if volts is None else round(volts, 1), fraction, switch_off, supply)
        if new != (self.bars, self.volts, self.fraction, self.switch_off, self.supply):
            self.bars, self.volts, self.fraction, self.switch_off, self.supply = new
            self.update()

    def paintEvent(self, _e):
        if self.bars is None:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        small = QFont("Segoe UI", 7)
        p.setFont(small)

        # --- connection bars
        color = GREEN if self.bars >= 3 else (YELLOW if self.bars == 2 else RED)
        for n in range(4):
            h = 6 + n * 5
            r = QRectF(4 + n * 7, 24 - h, 5, h)
            p.setPen(Qt.NoPen)
            p.setBrush(color if n < self.bars else GREY)
            p.drawRect(r)
        p.setPen(QColor("#555"))
        p.drawText(QRectF(0, 26, 36, 12), Qt.AlignCenter, "link" if self.bars else "LOST")

        # --- battery
        body = QRectF(44, 6, 40, 16)
        p.setPen(QPen(QColor("#777"), 1.4))
        p.setBrush(Qt.NoBrush)
        p.drawRoundedRect(body, 3, 3)
        p.setBrush(QColor("#777"))
        p.drawRect(QRectF(body.right() + 1, body.y() + 5, 3, 6))
        if self.fraction is not None and not self.switch_off:
            f = max(0.04, min(1.0, self.fraction))
            p.setPen(Qt.NoPen)
            p.setBrush(level_color(self.fraction))
            p.drawRoundedRect(QRectF(body.x() + 2, body.y() + 2, (body.width() - 4) * f, body.height() - 4), 2, 2)
        p.setPen(QColor("#b42828") if self.switch_off else QColor("#333"))
        if self.switch_off:
            text = "switch off"
        elif self.volts is None:
            text = "battery ?"
        else:
            text = f"power {self.volts:.1f} V" if self.supply else f"{self.volts:.1f} V"
        p.drawText(QRectF(34, 26, 74, 12), Qt.AlignCenter, text)
        if self.supply and not self.switch_off and self.volts is not None:
            # a small lightning bolt on the gauge: "power in", not a battery level
            p.setPen(QPen(QColor("#ffffff"), 1.6))
            p.drawPolyline([body.center() + d for d in (
                QPointF(2, -6), QPointF(-3, 1), QPointF(2, 1), QPointF(-2, 7))])
        p.end()
