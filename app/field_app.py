"""
MPRobotics GameField - Windows app version of the field program (laptop/field_controller.py).

    python field_app.py            the real field: robots over Bluetooth, Xbox pads (XInput)
    python field_app.py --demo     pretend robots and controllers, to try the app anywhere

Drag robots and controllers onto the Red, Blue and Green spots (in any order, each on its
own). Dropping onto a taken slot swaps the two; dragging back to its list takes it off the
field. Each spot's drive style is picked with the mouse. Menus: layouts, autonomous settings,
robot nicknames, controller test. The Python programs in laptop/ stay as the backup.
"""

import asyncio
import json
import math
import os
import sys
import time

from PySide6.QtCore import QEvent, QMimeData, QObject, Qt, QTimer
from PySide6.QtGui import QAction, QDrag, QFont, QKeySequence
from PySide6.QtWidgets import (QApplication, QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFileDialog,
                               QFrame, QGridLayout, QHBoxLayout, QInputDialog, QLabel, QMainWindow,
                               QMenu, QMessageBox, QPushButton, QLineEdit, QDoubleSpinBox, QScrollArea, QSpinBox, QVBoxLayout, QWidget)

import protocol as P
from links import DemoLink, DemoScanner, RobotLink, RobotScanner
from meters import RobotMeters
from pad_widget import PadPicture, StickCircle
from xinput import DemoPads, XInputPads

APP_NAME = "MPRobotics GameField"
MIME = "application/x-tetrix-item"           # "robot|XRP-220ec" or "controller|pad:0"
KEYBOARD = "keyboard"

if getattr(sys, "frozen", False):            # the portable .exe: settings live next to it
    HERE = os.path.dirname(sys.executable)
else:
    HERE = os.path.dirname(os.path.abspath(__file__))
SETTINGS_FILE = os.path.join(HERE, "field_app_settings.json")
LAST_LAYOUT_FILE = os.path.join(HERE, "last_field_layout.json")
OLD_ROBOTS_FILE = os.path.join(os.path.dirname(HERE), "laptop", "robots.json")   # nicknames from the Python programs

BANNER_COLORS = {"offline": "#3c3c42", "ready": "#1e468c", "auto": "#c86e14", "auto_end": "#be2323",
                 "pickup": "#3cc85a", "teleop": "#1e823c"}


PRACTICE_COLOR = "#555b66"     # practice mode's one spot: neutral grey


def controller_label(key):
    return "Keyboard (arrow keys)" if key == KEYBOARD else f"Controller {int(key.split(':')[1]) + 1}"


# ====================================================================== draggable cards
class Card(QFrame):
    """A robot or a controller that can be dragged: in its list, or sitting on a spot."""

    def __init__(self, window, kind, key, source):
        super().__init__()
        self.window, self.kind, self.key, self.source = window, kind, key, source   # source: "list" or spot index
        self.setFrameShape(QFrame.StyledPanel)
        self.setCursor(Qt.OpenHandCursor)
        row = QHBoxLayout(self)
        row.setContentsMargins(8, 4, 8, 4)
        lay = QVBoxLayout()
        lay.setSpacing(0)
        self.title = QLabel()
        self.title.setFont(QFont("Segoe UI", 10, QFont.Bold))
        self.sub = QLabel()
        self.sub.setStyleSheet("color: #666;")
        self.sub.setWordWrap(True)
        lay.addWidget(self.title)
        lay.addWidget(self.sub)
        lay.addStretch(1)
        row.addLayout(lay, 1)
        self.picture = None
        self.meters = None
        if kind == "robot":            # connection bars and battery, once connected
            self.meters = RobotMeters()
            row.addWidget(self.meters)
        if kind == "controller":       # live picture: press a button, it lights up (between matches)
            # smaller inside a field box, where height is tight
            self.picture = PadPicture("keyboard" if key == KEYBOARD else "pad", 0.8 if source == "list" else 0.62)
            self.picture.setToolTip("Press a button on this controller: it lights up here (between matches).")
            row.addWidget(self.picture)
        self._press = None
        self.setContextMenuPolicy(Qt.CustomContextMenu)
        self.customContextMenuRequested.connect(self.menu)

    def set_text(self, title, sub, dim=False, warn=False):
        self.title.setText(title)
        self.sub.setText(sub)
        self.sub.setStyleSheet("color: #b45a00; font-weight: bold;" if warn else "color: #666;")
        self.setStyleSheet("Card { background: %s; border: 1px solid #b8b8b8; border-radius: 4px; }"
                           % ("#ececec" if dim else "white"))

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self._press = e.position().toPoint()

    def mouseMoveEvent(self, e):
        if not self._press or (e.position().toPoint() - self._press).manhattanLength() < 6:
            return
        self._press = None
        if self.window.match_on:
            self.window.status_message("Stop the match before moving robots or controllers.")
            return
        drag = QDrag(self)
        mime = QMimeData()
        mime.setData(MIME, f"{self.kind}|{self.key}".encode())
        drag.setMimeData(mime)
        drag.setPixmap(self.grab())
        drag.setHotSpot(e.position().toPoint())
        drag.exec(Qt.MoveAction)

    def mouseDoubleClickEvent(self, e):
        self.window.identify(self.kind, self.key)

    def menu(self, pos):
        m = QMenu(self)
        if self.kind == "robot":
            m.addAction("Blink this robot", lambda: self.window.identify("robot", self.key))
            m.addAction("Robot info (board, nickname, power)...", lambda: self.window.robot_info(self.key))
            m.addAction("Rename...", lambda: self.window.rename_robot(self.key))
        elif self.key != KEYBOARD:
            m.addAction("Rumble this controller", lambda: self.window.identify("controller", self.key))
        if self.source != "list":
            m.addAction("Take off the field", lambda: self.window.remove(self.kind, self.key))
        m.exec(self.mapToGlobal(pos))


def _decode(event):
    if not event.mimeData().hasFormat(MIME):
        return None, None
    kind, key = bytes(event.mimeData().data(MIME)).decode().split("|", 1)
    return kind, key


class Slot(QFrame):
    """Where a robot or a controller goes on a spot."""

    def __init__(self, window, spot, kind):
        super().__init__()
        self.window, self.spot, self.kind = window, spot, kind
        self.setAcceptDrops(True)
        self.setFixedHeight(72) if kind == "robot" else self.setMinimumHeight(80)   # same height on every spot
        self.lay = QVBoxLayout(self)
        self.lay.setContentsMargins(4, 4, 4, 4)
        self.card = None
        self.empty = QLabel(f"Drag a {'robot' if kind == 'robot' else 'controller'} here")
        self.empty.setAlignment(Qt.AlignCenter)
        self.empty.setStyleSheet("color: #888;")
        self.lay.addWidget(self.empty)
        self._style(False)

    def _style(self, hover):
        self.setStyleSheet("Slot { border: 2px %s %s; border-radius: 6px; background: %s; }"
                           % ("solid" if hover else "dashed", "#2a7ad8" if hover else "#a0a0a0",
                              "#e4f0ff" if hover else "#fafafa"))

    def show_item(self, key):
        """Show the card for key (or the empty hint for None)."""
        if self.card and self.card.key == key:
            return self.card
        if self.card:
            self.card.setParent(None)
            self.card = None
        self.empty.setVisible(key is None)
        if key is not None:
            self.card = Card(self.window, self.kind, key, self.spot)
            self.lay.addWidget(self.card)
        return self.card

    def dragEnterEvent(self, e):
        kind, _ = _decode(e)
        if kind == self.kind and not self.window.match_on:
            e.acceptProposedAction()
            self._style(True)

    def dragLeaveEvent(self, e):
        self._style(False)

    def dropEvent(self, e):
        self._style(False)
        kind, key = _decode(e)
        if kind == self.kind:
            e.acceptProposedAction()
            self.window.place(kind, key, self.spot)


class ListPanel(QFrame):
    """The Robots or Controllers list; dropping an item here takes it off the field."""

    COLUMNS = 2

    def __init__(self, window, kind, title, hint):
        super().__init__()
        self.window, self.kind = window, kind
        self.setAcceptDrops(True)
        outer = QVBoxLayout(self)
        head = QLabel(title)
        head.setFont(QFont("Segoe UI", 13, QFont.Bold))
        outer.addWidget(head)
        h = QLabel(hint)
        h.setStyleSheet("color: #666;")
        h.setWordWrap(True)
        outer.addWidget(h)
        inner = QWidget()
        box = QVBoxLayout(inner)
        box.setContentsMargins(0, 0, 0, 0)
        self.grid = QGridLayout()             # cards in COLUMNS columns
        self.grid.setContentsMargins(0, 0, 0, 0)
        for c in range(self.COLUMNS):
            self.grid.setColumnStretch(c, 1)
        box.addLayout(self.grid)
        box.addStretch(1)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setWidget(inner)
        outer.addWidget(scroll, 1)
        self.cards = {}
        self._style(False)

    def _style(self, hover):
        self.setStyleSheet("ListPanel { border: 1px solid %s; border-radius: 6px; background: %s; }"
                           % ("#2a7ad8" if hover else "#c8c8c8", "#eef5ff" if hover else "#f5f5f5"))

    def sync(self, keys):
        """Make the list show exactly these keys, in this order; returns {key: Card}."""
        for k in list(self.cards):
            if k not in keys:
                self.cards.pop(k).setParent(None)
        for i, k in enumerate(keys):
            if k not in self.cards:
                self.cards[k] = Card(self.window, self.kind, k, "list")
            self.grid.addWidget(self.cards[k], i // self.COLUMNS, i % self.COLUMNS)
        return self.cards

    def dragEnterEvent(self, e):
        kind, _ = _decode(e)
        if kind == self.kind and not self.window.match_on:
            e.acceptProposedAction()
            self._style(True)

    def dragLeaveEvent(self, e):
        self._style(False)

    def dropEvent(self, e):
        self._style(False)
        kind, key = _decode(e)
        if kind == self.kind:
            e.acceptProposedAction()
            self.window.remove(kind, key)


class SpotBox(QFrame):
    """One field position: Red, Blue or Green."""

    def __init__(self, window, spot):
        super().__init__()
        self.window, self.spot = window, spot
        color = P.SPOT_COLORS[spot]
        self.setStyleSheet("SpotBox { border: 3px solid %s; border-radius: 8px; background: white; }" % color)
        lay = QVBoxLayout(self)
        self.head = head = QLabel(P.SPOT_NAMES[spot].upper())
        head.setAlignment(Qt.AlignCenter)
        head.setFont(QFont("Segoe UI", 13, QFont.Bold))
        lay.addWidget(head)
        self.set_look(False)
        self.robot_slot = Slot(window, spot, "robot")
        lay.addWidget(self.robot_slot)
        row = QHBoxLayout()
        self.blink = QPushButton("Blink")
        self.blink.setToolTip("Flash this robot's light so you can see which one it is")
        self.blink.clicked.connect(lambda: window.identify("robot", window.spots[spot]["robot"]))
        row.addWidget(self.blink)
        self.pause = QPushButton("Pause")
        self.pause.setToolTip("Hold this robot still: its controller is ignored until you press Resume.\n"
                              "(During autonomous the robot runs its own program; a pause takes hold\n"
                              "when driver control starts.)")
        self.pause.clicked.connect(lambda: window.toggle_pause(spot))
        row.addWidget(self.pause)
        lay.addLayout(row)
        self.ctrl_slot = Slot(window, spot, "controller")
        lay.addWidget(self.ctrl_slot)
        drive = QHBoxLayout()
        drive.addWidget(QLabel("Drive:"))
        self.mode = QComboBox()
        for m, name in P.DRIVE_MODES.items():
            self.mode.addItem(f"{m}  {name}", m)
        self.mode.setToolTip("\n".join(f"{m} {P.DRIVE_MODES[m]}: {P.DRIVE_HELP[m]}" for m in P.DRIVE_MODES))
        self.mode.currentIndexChanged.connect(lambda _i: window.set_mode(spot, self.mode.currentData()))
        drive.addWidget(self.mode, 1)
        lay.addLayout(drive)
        self.status = QLabel("-")
        self.status.setWordWrap(True)
        lay.addWidget(self.status)
        self.error = QLabel("")
        self.error.setStyleSheet("background: #b42828; color: white; font-weight: bold; padding: 3px; border-radius: 3px;")
        self.error.setAlignment(Qt.AlignCenter)
        self.error.hide()
        lay.addWidget(self.error)

    def set_look(self, practice):
        """Field mode: the spot's colour and name. Practice mode: one neutral 'YOUR ROBOT' spot."""
        color = PRACTICE_COLOR if practice else P.SPOT_COLORS[self.spot]
        self.head.setText("YOUR ROBOT" if practice else P.SPOT_NAMES[self.spot].upper())
        self.head.setStyleSheet(f"background: {color}; color: white; border-radius: 4px; padding: 3px;")
        self.setStyleSheet("SpotBox { border: 3px solid %s; border-radius: 8px; background: white; }" % color)


# ====================================================================== dialogs
class AutonomousDialog(QDialog):
    def __init__(self, parent, enabled, seconds):
        super().__init__(parent)
        self.setWindowTitle("Autonomous settings")
        lay = QVBoxLayout(self)
        self.on = QCheckBox("Run an autonomous period at the start of each match")
        self.on.setChecked(enabled)
        lay.addWidget(self.on)
        row = QHBoxLayout()
        row.addWidget(QLabel("Length:"))
        self.secs = QSpinBox()
        self.secs.setRange(*P.AUTO_SECONDS_RANGE)
        self.secs.setSuffix(" seconds")
        self.secs.setValue(seconds)
        row.addWidget(self.secs)
        row.addStretch(1)
        lay.addLayout(row)
        self.on.toggled.connect(self.secs.setEnabled)
        self.secs.setEnabled(enabled)
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        lay.addWidget(buttons)


class RobotInfoDialog(QDialog):
    """View or set a robot's own info (its robot.json): nickname, board, power input, normal power."""

    BOARD_TEXT = {"V2": "V2 adapter board (TETRIX motors)", "V1": "V1 adapter board (TETRIX motors)",
                  "XRP": "No adapter board (stock XRP motors)"}

    def __init__(self, window, link):
        super().__init__(window)
        self.link = link
        new = link.info_state == "none"
        self.setWindowTitle(("Set up robot info - " if new else "Robot info - ") + link.name)
        lay = QVBoxLayout(self)
        intro = QLabel(("<b>This robot has no robot info yet.</b> " if new else "") +
                       "This is saved <b>on the robot</b> (its robot.json file), so it goes with the robot to "
                       "any laptop or field.")
        intro.setWordWrap(True)
        lay.addWidget(intro)
        ver = link.info.get("ver")
        if not ver or P.version_tuple(ver) < P.version_tuple(P.ROBOT_NEEDS):
            vtext = (f"Robot software: {ver or 'older than 0.9.0'}. Please update this robot "
                     f"(laptop\\update_robot.py) to {P.VERSION}.")
        else:
            vtext = f"Robot software: {ver}"
        lay.addWidget(QLabel(vtext))
        grid = QGridLayout()
        grid.addWidget(QLabel("Nickname:"), 0, 0)
        self.nick = QLineEdit(link.info.get("nick") or window.settings["names"].get(link.name, ""))
        self.nick.setMaxLength(P.NICK_MAX)
        self.nick.setPlaceholderText(f"up to {P.NICK_MAX} letters")
        grid.addWidget(self.nick, 0, 1, 1, 2)
        grid.addWidget(QLabel("Board:"), 1, 0)
        self.board = QComboBox()
        for b, text in self.BOARD_TEXT.items():
            self.board.addItem(text, b)
        self.board.setCurrentIndex(max(0, self.board.findData(link.info.get("board") or link.board or "V2")))
        grid.addWidget(self.board, 1, 1, 1, 2)
        grid.addWidget(QLabel("Power input:"), 2, 0)
        self.inp = QComboBox()
        for k, text in P.POWER_INPUTS.items():
            self.inp.addItem(text, k)
        self.inp.setCurrentIndex(max(0, self.inp.findData(P.power_input(link.info, link.board))))
        grid.addWidget(self.inp, 2, 1, 1, 2)
        self.pwr_label = QLabel("Normal XRP power:")
        grid.addWidget(self.pwr_label, 3, 0)
        self.pwr = QDoubleSpinBox()
        self.pwr.setRange(4.0, 12.0)
        self.pwr.setSingleStep(0.1)
        self.pwr.setDecimals(2)
        self.pwr.setSuffix(" V")
        grid.addWidget(self.pwr, 3, 1)
        self.now = P.battery(link.batt_raw, "9V")[0] if link.batt_raw and link.batt_raw >= P.BATT_SWITCH_OFF_COUNTS else None
        self.use_now = QPushButton(f"Use the reading now ({self.now:.2f} V)" if self.now else "Use the reading now")
        self.use_now.setEnabled(bool(self.now))
        self.use_now.clicked.connect(lambda: self.pwr.setValue(self.now))
        grid.addWidget(self.use_now, 3, 2)
        self.pwr_help = QLabel("What the converter gives the XRP when the battery is good (for example 9.5 V from "
                               "a 9 V converter, 5.3 V from a 5 V one). The gauge turns yellow 5% below this "
                               "and red 8% below.")
        self.pwr_help.setWordWrap(True)
        self.pwr_help.setStyleSheet("color: #666;")
        grid.addWidget(self.pwr_help, 4, 1, 1, 2)
        lay.addLayout(grid)
        self.restart_note = QLabel("A new board takes effect after the robot restarts.")
        self.restart_note.setStyleSheet("color: #b45a00;")
        lay.addWidget(self.restart_note)
        buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        buttons.button(QDialogButtonBox.Save).setText("Save on the robot")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        lay.addWidget(buttons)
        self._saved_pwr = link.info.get("pwr") or (window.supply_normal(link) if P.is_supply(self.inp.currentData())
                                                   else None)
        self._running = link.board
        self.board.currentIndexChanged.connect(self._changed)
        self.inp.currentIndexChanged.connect(self._changed)
        self._changed()

    def _fits(self, volts, kind):
        nominal = P.POWER_NOMINAL.get(kind)
        return bool(volts and nominal and abs(volts - nominal) / nominal < 0.15)

    def _changed(self):
        kind = self.inp.currentData()
        converter = P.is_supply(kind)
        for w in (self.pwr_label, self.pwr, self.use_now, self.pwr_help):
            w.setVisible(converter)
        if converter and kind != getattr(self, "_kind", None):
            # a normal level that fits this converter: the saved one, else the reading now, else nominal
            for v in (self._saved_pwr, self.now, P.POWER_NOMINAL[kind]):
                if self._fits(v, kind):
                    self.pwr.setValue(v)
                    break
        self._kind = kind
        self.use_now.setEnabled(converter and self._fits(self.now, kind))
        self.restart_note.setVisible(bool(self._running) and self.board.currentData() != self._running)
        self.adjustSize()

    def values(self):
        """(nickname, board, power input, normal power volts or 0 = none) - nickname without commas."""
        nick = self.nick.text().replace(",", " ").strip()
        kind = self.inp.currentData()
        return nick, self.board.currentData(), kind, (round(self.pwr.value(), 2) if P.is_supply(kind) else 0)


class ValueTile(QLabel):
    """A small grey tile: the name the robot code uses, and its value. Orange when active."""

    def __init__(self, name):
        super().__init__()
        self.name = name
        self.setFixedSize(92, 40)
        self.setTextFormat(Qt.RichText)
        self.show_value(0.0, False)

    def show_value(self, value, active):
        text = ("1" if value else "0") if isinstance(value, bool) else f"{value:+.2f}"
        self.setText(f"<span style='font-size:8pt; color:#666'>{self.name}</span><br>"
                     f"<span style='font-size:12pt'>{text}</span>")
        self.setStyleSheet("QLabel { padding-left: 6px; border-left: 4px solid %s; background: %s; }"
                           % (("#ff9f1a", "#fff1dc") if active else ("#c7cdd3", "#f3f4f6")))


class PadPanel(QFrame):
    """Everything about one controller: buttons, sticks and triggers, two stick circles
    and a picture that lights up. Names are the ones the robot code uses (pad.a, pad.left_y...)."""

    def __init__(self, title, subtitle):
        super().__init__()
        self.setStyleSheet("PadPanel { background: white; border: 1px solid #ddd; border-radius: 6px; }")
        lay = QVBoxLayout(self)
        head = QLabel(title)
        head.setFont(QFont("Segoe UI", 16, QFont.Bold))
        lay.addWidget(head)
        sub = QLabel(subtitle)
        sub.setFont(QFont("Segoe UI", 10, QFont.Bold))
        lay.addWidget(sub)
        body = QHBoxLayout()
        left = QVBoxLayout()
        grid = QGridLayout()
        grid.setSpacing(6)
        self.tiles = {}
        for n, name in enumerate(P.PAD_BUTTONS):
            t = self.tiles[name] = ValueTile(name)
            grid.addWidget(t, n // 7, n % 7)
        left.addLayout(grid)
        grid = QGridLayout()
        grid.setSpacing(6)
        for n, name in enumerate(P.PAD_AXES):
            t = self.tiles[name] = ValueTile(name)
            grid.addWidget(t, 0, n)
        left.addLayout(grid)
        sticks = QHBoxLayout()
        self.left_circle, self.right_circle = StickCircle(120), StickCircle(120)
        for label, c in (("left stick", self.left_circle), ("right stick", self.right_circle)):
            col = QVBoxLayout()
            col.addWidget(c)
            l = QLabel(label)
            l.setAlignment(Qt.AlignCenter)
            l.setStyleSheet("color: #666;")
            col.addWidget(l)
            sticks.addLayout(col)
        sticks.addStretch(1)
        left.addLayout(sticks)
        body.addLayout(left)
        self.picture = PadPicture("pad", 1.9)
        body.addWidget(self.picture, 0, Qt.AlignTop)
        lay.addLayout(body)

    def show_pad(self, pad):
        pad = pad or P.empty_pad()
        for name, t in self.tiles.items():
            v = pad[name]
            t.show_value(v, bool(v))
        self.left_circle.set_xy(pad["left_x"], pad["left_y"])
        self.right_circle.set_xy(pad["right_x"], pad["right_y"])
        self.picture.set_state(pad, live=True)


class ControllerTestDialog(QDialog):
    """Live view of every controller: tiles with the names the robot code uses, stick circles
    and a picture that lights up. Works any time (it never drives a robot)."""

    def __init__(self, window):
        super().__init__(window)
        self.window = window
        self.setWindowTitle("Controller test")
        self.resize(1080, 720)
        lay = QVBoxLayout(self)
        tip = QLabel("Press buttons and move the sticks. Each tile shows the name your robot code uses "
                     "(pad.a, pad.left_y, ...). Double-click a controller's title to make it rumble.")
        tip.setWordWrap(True)
        lay.addWidget(tip)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        holder = QWidget()
        self.col = QVBoxLayout(holder)
        self.col.addStretch(1)
        scroll.setWidget(holder)
        lay.addWidget(scroll, 1)
        self.panels = {}
        self.keys = PadPicture("keyboard", 1.2)
        kb = QFrame()
        kb.setStyleSheet("QFrame { background: white; border: 1px solid #ddd; border-radius: 6px; }")
        row = QHBoxLayout(kb)
        t = QLabel("<span style='font-size:16pt; font-weight:bold'>Keyboard</span><br>"
                   "Arrow keys light up while this app is the selected window.")
        t.setStyleSheet("border: none;")
        row.addWidget(t, 1)
        row.addWidget(self.keys)
        self.col.insertWidget(0, kb)
        self.none = QLabel("No Xbox-style controller found. Plug one in by USB (or pair it), and it shows up here.")
        self.none.setStyleSheet("color: #b42828; font-weight: bold;")
        self.col.insertWidget(0, self.none)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.refresh)
        self.timer.start(33)
        self.refresh()

    def refresh(self):
        connected = sorted(self.window.pads.connected())
        if connected != sorted(self.panels):
            # controllers came or went: rebuild the list in controller order (keyboard stays last)
            for p in self.panels.values():
                self.col.removeWidget(p)
                p.deleteLater()
            self.panels = {}
            for n, i in enumerate(connected):
                p = self.panels[i] = PadPanel(f"Controller {i + 1}",
                                              f"Xbox-style controller  -  player light {i + 1}")
                p.mouseDoubleClickEvent = lambda _e, i=i: self.window.pads.rumble(i)
                self.col.insertWidget(1 + n, p)
        for i in connected:
            self.panels[i].show_pad(self.window.pads.read(i))
        self.none.setVisible(not connected)
        self.keys.set_state(arrows=self.window.arrows, live=True)


# ====================================================================== main window
class FieldWindow(QMainWindow):
    def __init__(self, demo=False):
        super().__init__()
        self.demo = demo
        self.setWindowTitle(APP_NAME + f" {P.VERSION}" + ("  (DEMO - pretend robots and controllers)" if demo else ""))
        self.resize(1180, 860)
        self.scanner = DemoScanner() if demo else RobotScanner()
        self.pads = DemoPads() if demo else XInputPads()
        self.Link = DemoLink if demo else RobotLink
        self.settings = self.load_settings()
        self.spots = [{"robot": None, "controller": None, "mode": 2} for _ in P.SPOT_NAMES]
        self.links = {}                # robot name -> RobotLink, for robots on the field
        self.paused = set()            # robot names held still (Pause button)
        self.arrows = set()            # arrow keys held right now
        self.match_on = False
        self.match_kind = "match"      # practice mode: "auto" (test autonomous), "drive" or "match"
        self.match_start = self.teleop_start = None
        self.auto_secs = 0
        self.layout_file = None
        self._closing = False
        self.build_ui()
        self.build_menus()
        self.load_layout(LAST_LAYOUT_FILE, quiet=True)
        self.set_app_mode(self.settings.get("app_mode", "field"), startup=True)
        QApplication.instance().installEventFilter(self)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.timer.start(33)           # ~30 times a second: read controllers, update the screen
        asyncio.ensure_future(self.scanner.start())

    # ------------------------------------------------------------------ settings
    def load_settings(self):
        s = {"auto_enabled": True, "auto_seconds": 20, "names": {}, "app_mode": "field"}
        try:
            with open(SETTINGS_FILE, encoding="utf-8") as f:
                s.update(json.load(f))
        except (OSError, ValueError):
            try:                       # first run: take the nicknames from the Python programs
                with open(OLD_ROBOTS_FILE, encoding="utf-8") as f:
                    s["names"] = json.load(f).get("names", {})
            except (OSError, ValueError):
                pass
        lo, hi = P.AUTO_SECONDS_RANGE
        s["auto_seconds"] = max(lo, min(hi, int(s.get("auto_seconds", 20))))
        return s

    def save_settings(self):
        try:
            with open(SETTINGS_FILE, "w", encoding="utf-8") as f:
                json.dump(self.settings, f, indent=2)
        except OSError as e:
            self.status_message(f"Could not save settings: {e}")

    def label(self, name):
        nick = self.settings["names"].get(name)
        return f"{nick} ({name})" if nick else name

    # ------------------------------------------------------------------ layouts
    def layout_data(self):
        return {"spots": [dict(s) for s in self.spots]}

    def save_layout(self, path=None, quiet=False):
        path = path or self.layout_file or LAST_LAYOUT_FILE
        try:
            with open(path, "w", encoding="utf-8") as f:
                json.dump(self.layout_data(), f, indent=2)
            if not quiet:
                self.status_message(f"Field layout saved: {os.path.basename(path)}")
        except OSError as e:
            QMessageBox.warning(self, APP_NAME, f"Could not save the layout:\n{e}")

    def save_layout_as(self):
        path, _ = QFileDialog.getSaveFileName(self, "Save field layout", os.path.join(HERE, "my field.json"),
                                              "Field layouts (*.json)")
        if path:
            self.layout_file = path
            self.save_layout(path)

    def open_layout(self):
        if self.match_on:
            return self.status_message("Stop the match before loading a layout.")
        path, _ = QFileDialog.getOpenFileName(self, "Open field layout", HERE, "Field layouts (*.json)")
        if path:
            self.load_layout(path)

    def load_layout(self, path, quiet=False):
        try:
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
            spots = data["spots"][:len(self.spots)]
        except (OSError, ValueError, KeyError, TypeError):
            if not quiet:
                QMessageBox.warning(self, APP_NAME, "That file isn't a field layout.")
            return
        self.clear_field(save=False)
        for i, s in enumerate(spots):
            if s.get("mode") in P.DRIVE_MODES:
                self.spots[i]["mode"] = s["mode"]
            if s.get("controller"):
                self.spots[i]["controller"] = s["controller"]
            if s.get("robot"):
                self.place("robot", s["robot"], i, quiet=True)
        if path != LAST_LAYOUT_FILE:
            self.layout_file = path
        self.refresh_all()
        self.autosave()
        if not quiet:
            self.status_message(f"Field layout loaded: {os.path.basename(path)}")

    def clear_field(self, save=True):
        if self.match_on:
            return self.status_message("Stop the match first.")
        for s in self.spots:
            if s["robot"]:
                self.drop_link(s["robot"])
            s["robot"] = s["controller"] = None
        self.refresh_all()
        if save:
            self.autosave()

    def autosave(self):
        self.save_layout(LAST_LAYOUT_FILE, quiet=True)

    # ------------------------------------------------------------------ placing things
    def where(self, kind, key):
        return next((i for i, s in enumerate(self.spots) if s[kind] == key), None)

    def place(self, kind, key, spot, quiet=False):
        """Put a robot or controller on a spot. If that slot is taken, the two swap
        (or, coming from the list, the one that was there goes back to the list)."""
        if self.match_on:
            return self.status_message("Stop the match before moving robots or controllers.")
        src = self.where(kind, key)
        if src == spot:
            return
        occupant = self.spots[spot][kind]
        self.spots[spot][kind] = key
        if src is not None:
            self.spots[src][kind] = occupant                   # swap (occupant may be None)
        elif occupant is not None and kind == "robot":
            self.drop_link(occupant)                           # back to the list
        if kind == "robot":
            for name, at in ((key, spot), (occupant, src)):
                if name is None or at is None:
                    continue
                link = self.links.get(name)
                if link is None:
                    link = self.links[name] = self.Link(name, self.scanner)
                    link.start()
                link.on_connect = [self.spot_color(at), f"MODE,{self.spots[at]['mode']}\n"]
                link.queue(self.spot_color(at))                   # its light turns its new spot's color
                link.queue(f"MODE,{self.spots[at]['mode']}\n")
                link.queue("BLINK\n")
        else:
            self.identify("controller", key)
            robot = self.spots[spot]["robot"]
            if robot and robot in self.links:
                self.links[robot].queue("BLINK\n")
        if not quiet:
            what = self.label(key) if kind == "robot" else controller_label(key)
            self.status_message(f"{what} -> {self.spot_name(spot)}" +
                                (f"   ({self.label(occupant) if kind == 'robot' else controller_label(occupant)} "
                                 f"{'-> ' + self.spot_name(src) if src is not None else 'back to the list'})"
                                 if occupant else ""))
        QTimer.singleShot(0, self.refresh_all)       # after the drag has fully finished
        self.autosave()

    def remove(self, kind, key):
        if self.match_on:
            return self.status_message("Stop the match before moving robots or controllers.")
        at = self.where(kind, key)
        if at is None:
            return
        self.spots[at][kind] = None
        if kind == "robot":
            self.drop_link(key)
        self.status_message(f"{self.label(key) if kind == 'robot' else controller_label(key)} is off the field "
                            f"({self.spot_name(at)} is free).")
        QTimer.singleShot(0, self.refresh_all)
        self.autosave()

    def toggle_pause(self, spot):
        name = self.spots[spot]["robot"]
        if not name:
            return
        if name in self.paused:
            self.paused.discard(name)
            self.status_message(f"{self.label(name)} resumed: its controller drives it again.")
        else:
            self.paused.add(name)
            if name in self.links:
                self.links[name].live = False
                self.links[name].set_pad(P.empty_pad())     # neutral right away
            self.status_message(f"{self.label(name)} PAUSED: held still until you press Resume.")
        self.refresh_all()

    def drop_link(self, name):
        self.paused.discard(name)
        link = self.links.pop(name, None)
        if link:
            asyncio.ensure_future(link.close())

    def set_mode(self, spot, mode):
        if mode is None or self.spots[spot]["mode"] == mode:
            return
        self.spots[spot]["mode"] = mode
        robot = self.spots[spot]["robot"]
        if robot in self.links:
            link = self.links[robot]
            link.queue(f"MODE,{mode}\n")
            link.on_connect = [self.spot_color(spot), f"MODE,{mode}\n"]
        self.status_message(f"{self.spot_name(spot)} drives with: {mode} {P.DRIVE_MODES[mode]}")
        self.autosave()

    def identify(self, kind, key):
        if kind == "robot":
            if key in self.links:
                self.links[key].queue("BLINK\n")
                self.status_message(f"Blinking {self.label(key)}")
            else:
                self.status_message("Put the robot on the field to connect to it; then it can blink.")
        elif key != KEYBOARD:
            self.pads.rumble(int(key.split(":")[1]))

    def rename_robot(self, name=None):
        if name is None:
            names = sorted(set(self.scanner.found) | set(self.links))
            if not names:
                return QMessageBox.information(self, APP_NAME, "No robots found yet.")
            name, ok = QInputDialog.getItem(self, "Rename robot", "Robot:", names, 0, False)
            if not ok:
                return
        nick, ok = QInputDialog.getText(self, "Rename robot", f"Nickname for {name} (empty = none):",
                                        text=self.settings["names"].get(name, ""))
        if ok:
            nick = nick.replace(",", " ").strip()[:P.NICK_MAX]
            if nick:
                self.settings["names"][name] = nick
            else:
                self.settings["names"].pop(name, None)
            self.save_settings()
            link = self.links.get(name)
            if (link and link.connected and not self.match_on
                    and link.info_status() in ("done", "none")):
                link.save_info(nick=nick)                      # the robot keeps it too
                self.status_message(f"Nickname saved on the robot {name}.")
            self.refresh_all()

    # ------------------------------------------------------------------ field / practice mode
    def practice(self):
        return self.settings.get("app_mode") == "practice"

    def spot_name(self, i):
        return "the robot spot" if self.practice() else P.SPOT_NAMES[i]

    def spot_color(self, i):
        """The COLOR line for a robot on spot i (practice mode: the robot's own orange)."""
        return "COLOR,-\n" if self.practice() else P.color_line(i)

    def set_app_mode(self, mode, startup=False):
        """Field mode (up to 3 robots, a match for all) or Practice mode (one robot: test autonomous,
        drive, or a full match). Practice uses the first spot only."""
        mode = "practice" if mode == "practice" else "field"
        if not startup and mode == self.settings.get("app_mode"):
            return
        if self.match_on:
            self.status_message("Stop first: the mode can only change between matches.")
            mode = self.settings.get("app_mode", "field")
        elif mode == "practice":
            extra = [s for s in self.spots[1:] if s["robot"] or s["controller"]]
            if extra and not startup:
                if QMessageBox.question(self, APP_NAME, "Practice mode uses one robot. Take the robots and "
                                        "controllers on Blue and Green off the field?") != QMessageBox.Yes:
                    mode = "field"
            if mode == "practice":
                for s in self.spots[1:]:
                    if s["robot"]:
                        self.drop_link(s["robot"])
                    s["robot"] = s["controller"] = None
        if self.settings.get("app_mode") != mode:
            self.settings["app_mode"] = mode
            self.save_settings()
        practice = mode == "practice"
        for i, b in enumerate(self.boxes):
            b.set_look(practice)
            b.setVisible(i == 0 or not practice)
        # practice: the one spot centred, not stretched across the whole window
        for i in range(self.field_row.count()):
            item = self.field_row.itemAt(i)
            is_box = item.widget() is not None
            self.field_row.setStretch(i, (2 if practice else 1) if is_box else (1 if practice else 0))
        self.field_title.setText("Practice" if practice else "Field")
        self.start_btn.setVisible(not practice)
        self.stop_btn.setText("Stop" if practice else "Stop match")
        for w in (self.test_auto_btn, self.drive_btn, self.full_btn):
            w.setVisible(practice)
        self.mode_box.blockSignals(True)
        self.mode_box.setCurrentIndex(self.mode_box.findData(mode))
        self.mode_box.blockSignals(False)
        robot = self.spots[0]["robot"]
        if robot in self.links:                       # its light: the spot colour, or its own orange
            self.links[robot].queue(self.spot_color(0))
            self.links[robot].on_connect = [self.spot_color(0), f"MODE,{self.spots[0]['mode']}\n"]
        if not startup:
            self.status_message("Practice mode: one robot. Test autonomous, Drive, or run a Full match."
                                if practice else "Field mode: up to 3 robots, one match for all.")
            self.autosave()
        self.refresh_all()

    def start_practice(self, kind):
        """Practice mode: "auto" = run only the autonomous, then stop; "drive" = driver control
        straight away; "match" = autonomous then driver control, like a real match."""
        secs = self.settings["auto_seconds"]
        self.start_match(kind=kind, auto_secs={"auto": secs, "drive": 0}.get(kind))

    # ------------------------------------------------------------------ the match
    def start_match(self, kind="match", auto_secs=None):
        if self.match_on:
            return
        ready = [(i, self.links[s["robot"]]) for i, s in enumerate(self.spots)
                 if s["robot"] in self.links and self.links[s["robot"]].connected]
        if not ready:
            return self.status_message("No robot on the field is connected yet.")
        s = self.settings
        self.auto_secs = auto_secs if auto_secs is not None else (s["auto_seconds"] if s["auto_enabled"] else 0)
        self.match_kind = kind
        for i, link in ready:
            link.error, link.auto_end = None, None
            link.queue(self.spot_color(i))
            link.queue(f"MODE,{self.spots[i]['mode']}\n")
            link.queue(f"AUTO,{self.auto_secs}\nSTART\n")
        self.match_on, self.match_start = True, time.monotonic()
        self.teleop_start = self.match_start if self.auto_secs == 0 else None
        missing = [self.spot_name(i) for i, sp in enumerate(self.spots)
                   if sp["robot"] and not (sp["robot"] in self.links and self.links[sp["robot"]].connected)]
        self.status_message({"auto": f"Testing autonomous ({self.auto_secs} s). Hands off the controller.",
                             "drive": "Driver control: drive!"}.get(kind, "Match started") +
                            (f" without: {', '.join(missing)}" if missing else ("" if kind != "match" else ".")))
        self.refresh_all()

    def stop_match(self):
        for link in self.links.values():
            link.queue("RESET\n")
        was = self.match_on
        self.match_on = False
        if was:
            self.status_message("Stopped. The robot is waiting for the next start." if self.practice()
                                else "Match stopped. Every robot is waiting for the next start.")
        self.refresh_all()

    def clock(self):
        """('AUTO', seconds left) or ('TELEOP', seconds since teleop began) or (None, 0)."""
        if not self.match_on:
            return None, 0
        now = time.monotonic()
        left = self.auto_secs - (now - self.match_start)
        in_auto = [l for l in self.links.values() if l.connected and l.state == "AUTO" and l.auto_end]
        if in_auto:
            left = max(l.auto_end for l in in_auto) - now
        if self.auto_secs > 0 and left > 0:
            return "AUTO", left
        if self.teleop_start is None:
            self.teleop_start = now
        return "TELEOP", now - self.teleop_start

    def autonomous_settings(self):
        if self.match_on:
            return self.status_message("Change autonomous between matches.")
        s = self.settings
        d = AutonomousDialog(self, s["auto_enabled"], s["auto_seconds"])
        if d.exec():
            s["auto_enabled"], s["auto_seconds"] = d.on.isChecked(), d.secs.value()
            self.save_settings()
            self.refresh_all()

    # ------------------------------------------------------------------ every 33 ms
    def keyboard_pad(self, mode):
        pad = P.empty_pad()
        fwd = P.KEY_SPEED if "Up" in self.arrows else (-P.KEY_SPEED if "Down" in self.arrows else 0.0)
        turn = P.KEY_SPEED if "Right" in self.arrows else (-P.KEY_SPEED if "Left" in self.arrows else 0.0)
        P.apply_drive(pad, fwd, turn, mode)
        return pad

    def read_controller(self, key, mode):
        if key is None:
            return P.empty_pad()
        if key == KEYBOARD:
            return self.keyboard_pad(mode) if self.isActiveWindow() else P.empty_pad()
        return self.pads.read(int(key.split(":")[1])) or P.empty_pad()

    def tick(self):
        for i, s in enumerate(self.spots):
            link = self.links.get(s["robot"])
            if link:
                # robots only get real stick values during a match, and not while paused
                link.live = self.match_on and s["robot"] not in self.paused and self.match_kind != "auto"
                link.set_pad(self.read_controller(s["controller"], s["mode"]))
        if self.match_on and self.match_kind == "auto" and self.clock()[0] == "TELEOP":
            self.stop_match()
            self.status_message("Autonomous test finished: the robot stopped. Test it again, or Drive.")
        self.update_pictures()
        self._screen_counter = getattr(self, "_screen_counter", 0) + 1
        if self._screen_counter % 3 == 0:            # the screen ~10 times a second is plenty
            self.refresh_all()

    def robot_status_text(self, link):
        """(text, warn) for a robot card on the field, including the robot-info state."""
        if not link:
            return "", False
        if not link.connected:
            return link.status, False
        state = link.info_status()
        if state == "reading":
            return "Connected - reading robot info...", False
        if state == "none":
            return "No robot info yet: right-click > Robot info", True
        if state == "silent":
            return "Connected, but the robot isn't answering: restart it", True
        if state == "old":
            return "Connected (older robot code: no robot info)", False
        if link.info.get("restart"):
            return f"Restart the robot to use board {link.info['restart']}", True
        return "Connected", False

    def sync_robot_info(self):
        """The robot's own nickname wins: copy it into this laptop's names (from a connected robot's
        info, or from the nickname a robot announces in its Bluetooth advertisement)."""
        heard = dict(getattr(self.scanner, "nicks", {}))
        for name, link in self.links.items():
            if link.info_state == "done":
                heard[name] = link.info.get("nick")
        for name, nick in heard.items():
            if nick and self.settings["names"].get(name) != nick:
                self.settings["names"][name] = nick
                self.save_settings()

    def robot_info(self, name=None):
        if self.match_on:
            return self.status_message("Change robot info between matches.")
        if name is None:
            names = [s["robot"] for s in self.spots if s["robot"]]
            if not names:
                return QMessageBox.information(self, APP_NAME, "Put the robot on the field first, so the "
                                               "app connects to it.")
            labels = [self.label(n) for n in names]
            choice, ok = QInputDialog.getItem(self, "Robot info", "Robot:", labels, 0, False)
            if not ok:
                return
            name = names[labels.index(choice)]
        link = self.links.get(name)
        if not link or not link.connected:
            return QMessageBox.information(self, APP_NAME, "Put the robot on the field and wait until it "
                                           "is connected; then its info can be read and changed.")
        if link.info_status() == "silent":
            return QMessageBox.information(self, APP_NAME, f"{self.label(name)} is connected but isn't answering: "
                                           "its program isn't running. Switch it off and on (or use "
                                           "Diagnostics > USB robot check > Restart robot).")
        if link.info_status() == "old":
            return QMessageBox.information(self, APP_NAME, f"{self.label(name)} has older robot code that "
                                           "doesn't keep robot info. Update it with the updater first.")
        if link.info_status() == "reading":
            return self.status_message("Still reading the robot's info - try again in a moment.")
        d = RobotInfoDialog(self, link)
        if d.exec():
            nick, board, inp, pwr = d.values()
            link.save_info(nick=nick, board=board, inp=inp, pwr=pwr)
            if nick:
                self.settings["names"][name] = nick
            else:
                self.settings["names"].pop(name, None)
            self.save_settings()
            self.status_message(f"Saving robot info on {name}...")
            self.refresh_all()

    def show_meters(self, card, link):
        """Connection bars and battery on a robot's card (blank until it is connected)."""
        if not card.meters:
            return
        bars = link.health() if link else None
        kind = P.power_input(link.info, link.board) if link else None
        supply = bool(link and P.is_supply(kind))
        normal = self.supply_normal(link) if supply else None
        volts, fraction, off = P.battery(link.batt_raw, kind, normal) if link else (None, None, False)
        card.meters.set_state(bars, volts, fraction, off, supply)
        if bars is None:
            card.meters.setToolTip("")
            return
        quiet = time.monotonic() - link.last_heard if link.last_heard else None
        tip = [f"Connection: {bars} of 4 bars",
               f"  controller updates reaching the robot: {link.rate():.1f} per second",
               f"  robot last answered: {quiet:.1f} s ago" if quiet is not None else "  robot has not answered yet"]
        if off:
            tip.append("Battery: the robot's power switch is OFF (it is running on USB power)")
        elif volts is None:
            tip.append("Battery: no report (this robot needs the new robot code)")
        elif supply:
            tip.append(f"XRP power: {volts:.2f} V from the robot's {kind} converter;"
                       f" its normal level is {normal:.1f} V.\n"
                       "  This is NOT the 12 V battery's charge: it stays at the normal level until the\n"
                       "  battery is nearly flat, then drops. Yellow or red = charge or change the battery now.")
        else:
            tip.append(f"Battery: {volts:.2f} V ({fraction * 100:.0f}%, 4 AA batteries)."
                       "  It dips while the motors work hard.")
        card.meters.setToolTip("\n".join(tip))

    def supply_normal(self, link):
        """A TETRIX robot's normal XRP supply volts: the highest reading seen (learned and saved)."""
        if link.info.get("pwr"):
            return link.info["pwr"]          # saved on the robot (robot.json)
        if link.info.get("input") in P.POWER_NOMINAL and link.batt_raw is None:
            return P.POWER_NOMINAL[link.info["input"]]
        table = self.settings.setdefault("supply_normal", {})
        known = table.get(link.name, P.SUPPLY_KNOWN.get(link.name))
        if link.batt_raw is not None and link.batt_raw >= P.BATT_SWITCH_OFF_COUNTS:
            now = round(link.batt_raw * P.BATT_VOLTS_PER_COUNT, 2)
            if known is None or now > known + 0.05:
                table[link.name] = known = now
                self.save_settings()
        return known

    def usb_check(self):
        if self.match_on:
            return self.status_message("Stop the match first: checking a robot stops its program.")
        from diagnostics import UsbCheckDialog
        UsbCheckDialog(self, os.path.join(HERE, "robot_backups")).exec()

    def reset_supply_levels(self):
        self.settings["supply_normal"] = {}
        self.save_settings()
        self.status_message("XRP power levels will be learned again from each TETRIX robot's next readings.")

    def update_pictures(self):
        """Light up what is pressed on every controller picture - only between matches."""
        live = not self.match_on
        states = {}
        if live:
            for i in self.pads.connected():
                states[f"pad:{i}"] = self.pads.read(i)
        arrows = self.arrows if self.isActiveWindow() else set()
        cards = list(self.ctrl_list.cards.values()) + [b.ctrl_slot.card for b in self.boxes if b.ctrl_slot.card]
        for card in cards:
            if card.picture:
                card.picture.set_state(states.get(card.key), arrows if card.key == KEYBOARD else None, live)

    # ------------------------------------------------------------------ keyboard
    def eventFilter(self, obj, e):
        t = e.type()
        if t in (QEvent.KeyPress, QEvent.KeyRelease) and not e.isAutoRepeat():
            names = {Qt.Key_Up: "Up", Qt.Key_Down: "Down", Qt.Key_Left: "Left", Qt.Key_Right: "Right"}
            if e.key() in names:
                (self.arrows.add if t == QEvent.KeyPress else self.arrows.discard)(names[e.key()])
                if self.match_on and any(s["controller"] == KEYBOARD for s in self.spots):
                    return True                      # during a match the arrows drive, nothing else
        elif t == QEvent.WindowDeactivate and obj is self:
            self.arrows.clear()                      # window lost focus: let go of every key
        return super().eventFilter(obj, e)

    # ------------------------------------------------------------------ screen
    def build_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)

        top = QHBoxLayout()
        self.banner = QLabel()
        self.banner.setAlignment(Qt.AlignCenter)
        self.banner.setMinimumHeight(110)
        self.banner.setFont(QFont("Segoe UI", 22, QFont.Bold))
        top.addWidget(self.banner, 1)
        buttons = QVBoxLayout()
        self.mode_box = QComboBox()
        self.mode_box.addItem("Field mode (up to 3 robots)", "field")
        self.mode_box.addItem("Practice mode (one robot)", "practice")
        self.mode_box.setToolTip("Field: a match for up to 3 robots.\n"
                                 "Practice: one robot - test its autonomous, drive it, or run a full match.")
        self.mode_box.currentIndexChanged.connect(lambda _i: self.set_app_mode(self.mode_box.currentData()))
        buttons.addWidget(self.mode_box)
        self.test_auto_btn = QPushButton("Test autonomous")
        self.test_auto_btn.setToolTip("Run only the robot's autonomous, then stop (length: Match > Autonomous settings)")
        self.test_auto_btn.clicked.connect(lambda: self.start_practice("auto"))
        self.drive_btn = QPushButton("Drive")
        self.drive_btn.setToolTip("Driver control straight away, no autonomous")
        self.drive_btn.clicked.connect(lambda: self.start_practice("drive"))
        self.full_btn = QPushButton("Full match")
        self.full_btn.setToolTip("Autonomous, then driver control - like a real match")
        self.full_btn.clicked.connect(lambda: self.start_practice("match"))
        for b in (self.test_auto_btn, self.drive_btn, self.full_btn):
            b.setMinimumSize(150, 34)
            b.setFont(QFont("Segoe UI", 10, QFont.Bold))
            buttons.addWidget(b)
        self.start_btn = QPushButton("Start match")
        self.start_btn.setMinimumSize(150, 44)
        self.start_btn.setFont(QFont("Segoe UI", 11, QFont.Bold))
        self.start_btn.clicked.connect(self.start_match)
        self.stop_btn = QPushButton("Stop match")
        self.stop_btn.setMinimumSize(150, 44)
        self.stop_btn.setFont(QFont("Segoe UI", 11, QFont.Bold))
        self.stop_btn.clicked.connect(self.stop_match)
        buttons.addWidget(self.start_btn)
        buttons.addWidget(self.stop_btn)
        top.addLayout(buttons)
        root.addLayout(top)

        self.field_title = title = QLabel("Field")
        title.setFont(QFont("Segoe UI", 13, QFont.Bold))
        root.addWidget(title)
        self.field_row = field = QHBoxLayout()   # the spots side by side, like the real field
        field.addStretch(0)                       # (the stretches centre the one practice spot)
        self.boxes = [SpotBox(self, i) for i in range(len(P.SPOT_NAMES))]
        for b in self.boxes:
            field.addWidget(b, 1)
        field.addStretch(0)
        root.addLayout(field)
        cols = QHBoxLayout()                  # under the field: robots and controllers
        self.robot_list = ListPanel(self, "robot", "Robots",
                                    "Robots that are on. Drag one onto a spot; drag it back here to take it off. "
                                    "Double-click to blink it.")
        cols.addWidget(self.robot_list, 1)
        self.ctrl_list = ListPanel(self, "controller", "Controllers",
                                   "Xbox controllers plugged in, and the keyboard. Drag onto a spot under its robot. "
                                   "Double-click a controller to rumble it.")
        cols.addWidget(self.ctrl_list, 1)
        root.addLayout(cols, 1)
        self.statusBar().showMessage("Drag robots and controllers onto the field.")

    def build_menus(self):
        mb = self.menuBar()
        f = mb.addMenu("&File")
        self._act(f, "&Open field layout...", self.open_layout, QKeySequence.Open)
        self._act(f, "&Save field layout", lambda: self.save_layout(), QKeySequence.Save)
        self._act(f, "Save field layout &as...", self.save_layout_as, QKeySequence("Ctrl+Shift+S"))
        f.addSeparator()
        self._act(f, "&Clear the field", self.clear_field)
        f.addSeparator()
        self._act(f, "E&xit", self.close, QKeySequence("Alt+F4"))
        m = mb.addMenu("&Match")
        self._act(m, "&Start match", self.start_match, QKeySequence("F5"))
        self._act(m, "S&top match", self.stop_match, QKeySequence("F6"))
        m.addSeparator()
        self._act(m, "Practice: &test autonomous", lambda: self.practice() and self.start_practice("auto"),
                  QKeySequence("F7"))
        self._act(m, "Practice: &drive", lambda: self.practice() and self.start_practice("drive"), QKeySequence("F8"))
        m.addSeparator()
        self._act(m, "&Autonomous settings...", self.autonomous_settings)
        r = mb.addMenu("&Robots")
        self._act(r, "Robot &info (board, nickname, power)...", self.robot_info)
        self._act(r, "&Rename a robot...", self.rename_robot)
        self._act(r, "B&link one robot...", self.blink_one)
        self._act(r, "&Blink every robot on the field", self.blink_all, QKeySequence("Ctrl+B"))
        self._act(r, "Re-learn TETRIX XRP power levels", self.reset_supply_levels)
        v = mb.addMenu("&View")
        self._act(v, "&Field mode (up to 3 robots)", lambda: self.set_app_mode("field"))
        self._act(v, "&Practice mode (one robot)", lambda: self.set_app_mode("practice"))
        v.addSeparator()
        self._act(v, "&Controller test...", lambda: ControllerTestDialog(self).exec())
        d = mb.addMenu("&Diagnostics")
        self._act(d, "&USB robot check...", self.usb_check)
        h = mb.addMenu("&Help")
        self._act(h, "&How to set up a match", self.show_help, QKeySequence("F1"))
        self._act(h, "&About", lambda: QMessageBox.about(
            self, APP_NAME, f"{APP_NAME}  version {P.VERSION}\nRuns a match for up to 3 robots from one laptop.\n"
                            "MPRobotics 1168 - Malvern Preparatory School\n\n"
                            "The Python field program (laptop/field_controller.py) stays as the backup."))

    def _act(self, menu, text, fn, shortcut=None):
        a = QAction(text, self)
        if shortcut is not None:
            a.setShortcut(shortcut)
        a.triggered.connect(fn)
        menu.addAction(a)
        return a

    def blink_one(self):
        on_field = [(self.spot_name(i), s["robot"]) for i, s in enumerate(self.spots) if s["robot"]]
        if not on_field:
            return QMessageBox.information(self, APP_NAME, "Put a robot on the field first; then it can blink.")
        labels = [f"{spot}: {self.label(name)}" for spot, name in on_field]
        choice, ok = QInputDialog.getItem(self, "Blink one robot", "Robot:", labels, 0, False)
        if ok:
            self.identify("robot", on_field[labels.index(choice)][1])

    def blink_all(self):
        for link in self.links.values():
            link.queue("BLINK\n")
        self.status_message("Blinking every robot on the field.")

    def show_help(self):
        QMessageBox.information(self, "How to set up a match",
            "1. Switch the robots on. They appear in the Robots list.\n"
            "2. Drag each robot onto Red, Blue or Green. Its light turns that color.\n"
            "3. Drag a controller (or the Keyboard) onto the Controller slot of each spot.\n"
            "   Double-click a controller to make it rumble; double-click a robot to blink it.\n"
            "4. Pick each spot's drive style with its Drive box.\n"
            "5. Match > Autonomous settings sets the autonomous length (or turns it off).\n"
            "6. Start match (F5) starts every robot at once. Stop match (F6) stops them all.\n\n"
            "Drop onto a taken slot to swap. Drag back to its list to take something off.\n"
            "Nothing can be moved during a match.\n"
            "The Keyboard drives with the arrow keys, only while this window is selected.")

    def status_message(self, text):
        self.statusBar().showMessage(text, 8000)

    def refresh_all(self):
        # banner + buttons
        phase, t = self.clock()
        connected = sum(1 for s in self.spots if s["robot"] in self.links and self.links[s["robot"]].connected)
        on_field = sum(1 for s in self.spots if s["robot"])
        st = self.settings
        auto_txt = f"Autonomous {st['auto_seconds']} s" if st["auto_enabled"] else "Autonomous OFF"
        if self.practice():
            auto_txt = f"Autonomous {st['auto_seconds']} s"
        if phase == "AUTO" and self.match_kind == "auto":
            text, bg = f"TESTING AUTONOMOUS  {P.clock(math.ceil(t))}\nHands off the controller", BANNER_COLORS["auto"]
        elif phase == "AUTO":
            ending = t <= P.GET_READY_SECONDS
            text, bg = f"AUTONOMOUS  {P.clock(math.ceil(t))}\n" + ("GET READY TO DRIVE!" if ending else "Hands off the controllers"), \
                BANNER_COLORS["auto_end" if ending else "auto"]
        elif phase == "TELEOP":
            if t < P.PICKUP_SECONDS:
                text, bg = "PICK UP CONTROLLERS!", BANNER_COLORS["pickup"]
            else:
                text, bg = f"DRIVER CONTROL  {P.clock(t)}", BANNER_COLORS["teleop"]
        elif connected and self.practice():
            text, bg = f"READY  -  {self.label(self.spots[0]['robot'])}\n{auto_txt}", BANNER_COLORS["ready"]
        elif connected:
            text, bg = f"READY  -  {connected} of {on_field} robots connected\n{auto_txt}", BANNER_COLORS["ready"]
        else:
            if self.practice():
                text = "Drag your robot onto the robot spot" if on_field == 0 else "Connecting to the robot..."
            else:
                text = "Drag robots onto the field" if on_field == 0 else "Connecting to the robots..."
            if self.scanner.error:
                text = "Bluetooth problem: " + self.scanner.error[:60]
            text, bg = text + f"\n{auto_txt}", BANNER_COLORS["offline"]
        self.banner.setText(text)
        self.banner.setStyleSheet(f"background: {bg}; color: white; border-radius: 10px; padding: 6px;")
        for b in (self.start_btn, self.test_auto_btn, self.drive_btn, self.full_btn):
            b.setEnabled(not self.match_on and connected > 0)
        self.stop_btn.setEnabled(self.match_on)
        self.mode_box.setEnabled(not self.match_on)

        self.sync_robot_info()
        # field boxes
        for i, (s, box) in enumerate(zip(self.spots, self.boxes)):
            card = box.robot_slot.show_item(s["robot"])
            link = self.links.get(s["robot"])
            if card:
                text, warn = self.robot_status_text(link)
                card.set_text(self.label(s["robot"]), text, warn=warn)
                self.show_meters(card, link)
            card = box.ctrl_slot.show_item(s["controller"])
            if card:
                plugged = s["controller"] == KEYBOARD or int(s["controller"].split(":")[1]) in self.pads.connected()
                card.set_text(controller_label(s["controller"]),
                              ("arrow keys (window selected)" if s["controller"] == KEYBOARD else "plugged in")
                              if plugged else "NOT PLUGGED IN", dim=not plugged)
            box.blink.setEnabled(bool(link and link.connected))
            paused = s["robot"] in self.paused
            box.pause.setEnabled(bool(s["robot"]))
            box.pause.setText("Resume" if paused else "Pause")
            box.pause.setStyleSheet("QPushButton { background: #ff9f1a; font-weight: bold; }" if paused else "")
            box.mode.blockSignals(True)
            box.mode.setCurrentIndex(box.mode.findData(s["mode"]))
            box.mode.setEnabled(not self.match_on)
            box.mode.blockSignals(False)
            if link:
                state = {"WAITING": "waiting", "AUTO": "autonomous", "TELEOP": "driver control"}.get(link.state, "-")
                box.status.setText(("PAUSED (held still)   |   " if paused else "") +
                                   f"Robot: {state}   |   updates {link.rate():.1f}/s")
                box.error.setVisible(bool(link.error))
                box.error.setText(f"ROBOT CODE ERROR ({(link.error or '').lower()})")
            else:
                box.status.setText("No robot")
                box.error.hide()

        # robots column
        now = time.monotonic()
        visible = {n for n, (_r, seen, _d) in self.scanner.found.items() if now - seen < P.ROBOT_LIST_SECONDS}
        names = sorted(visible | set(self.links), key=lambda n: (self.settings["names"].get(n, "~"), n))
        for name, card in self.robot_list.sync(names).items():
            at = self.where("robot", name)
            rssi = self.scanner.found.get(name, (None,))[0]
            bars = "" if rssi is None else "▮" * (4 if rssi > -60 else 3 if rssi > -70 else 2 if rssi > -80 else 1)
            card.set_text(self.label(name), (f"on {self.spot_name(at)}   " if at is not None else "") + bars,
                          dim=at is not None)
            self.show_meters(card, self.links.get(name))

        # controllers column
        keys = [f"pad:{i}" for i in self.pads.connected()] + [KEYBOARD]
        keys += [s["controller"] for s in self.spots if s["controller"] and s["controller"] not in keys]
        for key, card in self.ctrl_list.sync(keys).items():
            at = self.where("controller", key)
            plugged = key == KEYBOARD or int(key.split(":")[1]) in self.pads.connected()
            card.set_text(controller_label(key), (f"on {self.spot_name(at)}" if at is not None else "") +
                          ("" if plugged else "  - not plugged in"), dim=at is not None or not plugged)

    # ------------------------------------------------------------------ closing
    def closeEvent(self, e):
        if self._closing:
            e.accept()
            return
        if self.match_on and QMessageBox.question(self, APP_NAME, "A match is running. Stop every robot and quit?") \
                != QMessageBox.Yes:
            e.ignore()
            return
        e.ignore()
        self._closing = True
        asyncio.ensure_future(self.shutdown())

    async def shutdown(self):
        self.match_on = False
        for link in self.links.values():
            link.live = False
            link.queue("RESET\n")
        await asyncio.sleep(0.4)
        await asyncio.gather(*(l.close() for l in self.links.values()), return_exceptions=True)
        await self.scanner.stop()
        self.pads.stop_all_rumble()
        self.autosave()
        self.close()
        QApplication.instance().quit()


async def selftest(win):
    """--selftest: a quick demo run that checks the packaged app has everything it needs."""
    lines = []
    try:
        import bleak                                            # the real Bluetooth parts are packaged
        from bleak.backends.winrt.util import allow_sta        # noqa: F401
        bleak.BleakScanner()
        lines.append("bleak OK")
        lines.append("xinput OK" if XInputPads().available() else "xinput MISSING")
        import diagnostics                                      # noqa: F401  (Diagnostics menu)
        import usb_check
        lines.append(f"usb check ({len(usb_check.find_ports())} USB serial ports) OK")
        await asyncio.sleep(1.2)
        win.place("robot", "XRP-220ec", 0)
        win.place("controller", "pad:0", 0)
        await asyncio.sleep(1.2)
        win.settings["auto_enabled"] = False
        win.start_match()
        await asyncio.sleep(1.0)
        link = win.links["XRP-220ec"]
        lines.append(f"match {'OK' if win.match_on and link.state == 'TELEOP' else 'FAILED'}")
        win.stop_match()
        await asyncio.sleep(0.5)
        win.set_app_mode("practice")
        win.start_practice("drive")
        await asyncio.sleep(1.0)
        lines.append(f"practice {'OK' if win.match_on and link.state == 'TELEOP' else 'FAILED'}")
        win.stop_match()
        win.set_app_mode("field")
        lines.append("RESULT: PASS" if all(l.endswith("OK") for l in lines) else "RESULT: FAIL")
    except Exception as e:
        lines.append(f"RESULT: FAIL {type(e).__name__}: {e}")
    with open(os.path.join(HERE, "selftest_result.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    win._closing = True
    QApplication.instance().quit()


def main():
    test = "--selftest" in sys.argv
    demo = "--demo" in sys.argv or test
    if test:
        global SETTINGS_FILE, LAST_LAYOUT_FILE
        SETTINGS_FILE = os.path.join(HERE, "selftest_settings.json")      # leave the real ones alone
        LAST_LAYOUT_FILE = os.path.join(HERE, "selftest_layout.json")
    if sys.platform == "win32" and not demo:
        from bleak.backends.winrt.util import allow_sta
        allow_sta()                    # Qt pumps Windows messages, which Bluetooth needs
    import qasync
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    loop = qasync.QEventLoop(app)
    asyncio.set_event_loop(loop)
    win = FieldWindow(demo=demo)
    win.show()
    if test:
        asyncio.ensure_future(selftest(win))
    with loop:
        loop.run_forever()


if __name__ == "__main__":
    main()
