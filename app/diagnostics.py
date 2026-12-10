"""
Diagnostics > USB robot check: what is plugged in, what it is, what it runs at power-on,
and (only when the teacher clicks) make the TETRIX program its start-up program or restart it.
"""

import html
import os
from concurrent.futures import ThreadPoolExecutor

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (QDialog, QHBoxLayout, QLabel, QListWidget, QListWidgetItem, QMessageBox,
                               QPushButton, QTextBrowser, QVBoxLayout)

import usb_check as U

OK, WARN, BAD = "#2e9e48", "#c98a00", "#c83c3c"
NO_ROBOT_HELP = """
<h3>No robot found on USB</h3>
<ul>
<li>Plug the robot into this laptop with a USB cable. The robot doesn't need its power switch on for this check.</li>
<li><b>Try another cable.</b> Some USB cables only charge and carry no data, and Windows then sees nothing at all.</li>
<li>Try another USB port on the laptop, or unplug and plug the robot in again.</li>
<li>First-generation XRPs (the older board) are found too.</li>
</ul>"""


class UsbCheckDialog(QDialog):
    def __init__(self, window, backup_dir):
        super().__init__(window)
        self.window, self.backup_dir = window, backup_dir
        self.setWindowTitle("Diagnostics - USB robot check")
        self.resize(820, 640)
        self.pool = ThreadPoolExecutor(max_workers=1)
        self.job = None
        self.info = {}              # port -> last check result
        lay = QVBoxLayout(self)
        tip = QLabel("Plug one robot in with a USB cable. <b>Check</b> only looks: it changes nothing on the "
                     "robot (it stops the robot's program while it looks, then restarts the robot).")
        tip.setWordWrap(True)
        lay.addWidget(tip)
        row = QHBoxLayout()
        self.ports = QListWidget()
        self.ports.setMaximumHeight(90)
        self.ports.currentItemChanged.connect(lambda *_: self.show_current())
        self.ports.itemDoubleClicked.connect(lambda *_: self.check())
        row.addWidget(self.ports, 1)
        col = QVBoxLayout()
        self.check_btn = QPushButton("Check")
        self.check_btn.setDefault(True)
        self.check_btn.clicked.connect(self.check)
        self.startup_btn = QPushButton("Make TETRIX the start-up program...")
        self.startup_btn.clicked.connect(self.set_startup)
        self.restart_btn = QPushButton("Restart robot...")
        self.restart_btn.setToolTip("The robot runs its power-on program again (like pressing its RESET button)")
        self.restart_btn.clicked.connect(self.restart)
        for b in (self.check_btn, self.startup_btn, self.restart_btn):
            col.addWidget(b)
        col.addStretch(1)
        row.addLayout(col)
        lay.addLayout(row)
        self.report = QTextBrowser()
        self.report.setFont(QFont("Segoe UI", 10))
        lay.addWidget(self.report, 1)
        self.busy = QLabel("")
        self.busy.setStyleSheet("color: #1e468c; font-weight: bold;")
        lay.addWidget(self.busy)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.poll)
        self.timer.start(300)
        self._port_tick = 0
        self.refresh_ports()

    # ---------------------------------------------------------------- ports
    def refresh_ports(self):
        found = U.find_ports()
        keep = self.current_port()
        now = [(p, d, x) for p, d, x in found]
        shown = [(self.ports.item(i).data(Qt.UserRole), self.ports.item(i).text()) for i in range(self.ports.count())]
        want = [(p, f"{p}  -  {d}") for p, d, _x in now]
        if shown != want:
            self.ports.clear()
            for p, text in want:
                it = QListWidgetItem(text)
                it.setData(Qt.UserRole, p)
                self.ports.addItem(it)
            for i in range(self.ports.count()):
                if self.ports.item(i).data(Qt.UserRole) == keep:
                    self.ports.setCurrentRow(i)
            if self.ports.currentRow() < 0 and self.ports.count():
                self.ports.setCurrentRow(0)
            for p in list(self.info):
                if p not in [w[0] for w in want]:
                    self.info.pop(p)          # unplugged: forget what we saw
        self.show_current()

    def current_port(self):
        it = self.ports.currentItem()
        return it.data(Qt.UserRole) if it else None

    # ---------------------------------------------------------------- background jobs
    def run(self, what, fn, done):
        if self.job:
            return
        self.busy.setText(what)
        self.job = (self.pool.submit(fn), done)
        self.update_buttons()

    def poll(self):
        self._port_tick += 1
        if self.job and self.job[0].done():
            fut, done = self.job
            self.job = None
            self.busy.setText("")
            try:
                done(fut.result(), None)
            except U.RobotError as e:
                done(None, str(e))
            except Exception as e:                  # anything unexpected: still say it plainly
                done(None, f"Unexpected problem: {e}")
            self.update_buttons()
        elif not self.job and self._port_tick % 5 == 0:
            self.refresh_ports()                     # notice plugging and unplugging

    def update_buttons(self):
        port = self.current_port()
        idle = self.job is None and not self.window.match_on
        info = self.info.get(port)
        self.check_btn.setEnabled(idle and port is not None)
        ok, why = U.can_set_startup(info) if isinstance(info, dict) else (False, "Check the robot first.")
        self.startup_btn.setEnabled(idle and ok)
        self.startup_btn.setToolTip(why or "Back up the robot's launcher, then make it run tetrix_match.py at power-on")
        self.restart_btn.setEnabled(idle and isinstance(info, dict))

    # ---------------------------------------------------------------- actions
    def check(self):
        port = self.current_port()
        if port is None:
            return
        if self.window.match_on:
            return self.say_error("Stop the match first: checking a robot stops its program.")
        self.report.setHtml(f"<p>Checking {port}... (if it takes long, press the robot's RESET button)</p>")
        self.run(f"Checking the robot on {port}...", lambda: U.inspect(port),
                 lambda info, err: self.checked(port, info, err))

    def checked(self, port, info, err):
        self.info[port] = info if info else err
        self.show_current()

    def set_startup(self):
        port = self.current_port()
        info = self.info.get(port)
        if not isinstance(info, dict):
            return
        answer = QMessageBox.question(
            self, "Make TETRIX the start-up program",
            f"{info['NAME']} now runs {info['LAUNCH']} when it is switched on.\n\n"
            "Change it to run the TETRIX match program (tetrix_match.py) instead?\n"
            f"Its launcher (main.py) is backed up first, to:\n{self.backup_dir}\n\n"
            "The other program stays on the robot; nothing is deleted.")
        if answer != QMessageBox.Yes:
            return
        self.run("Changing the start-up program...", lambda: U.set_startup(port, self.backup_dir),
                 lambda path, err: self.startup_done(port, path, err))

    def startup_done(self, port, path, err):
        if err:
            return self.say_error(err)
        self.info.pop(port, None)
        self.window.status_message("Start-up program changed; old launcher backed up to " + path)
        self.check()                                   # show the new state

    def restart(self):
        port = self.current_port()
        info = self.info.get(port)
        name = info.get("NAME", port) if isinstance(info, dict) else port
        launch = info.get("LAUNCH", "its power-on program") if isinstance(info, dict) else "its power-on program"
        if QMessageBox.question(self, "Restart robot",
                                f"Restart {name}? It runs {launch} again.\n\n"
                                "If that program drives the motors, lift the wheels or give it room.") != QMessageBox.Yes:
            return
        self.run("Restarting...", lambda: U.restart(port), lambda _r, err: self.restarted(port, err))

    def restarted(self, port, err):
        if err:
            return self.say_error(err)
        self.info.pop(port, None)
        self.report.setHtml("<p>Restarted. The robot runs its power-on program now.</p>")

    # ---------------------------------------------------------------- the report
    def say_error(self, text):
        self.report.setHtml(f"<h3 style='color:{BAD}'>Problem</h3><p>{html.escape(text)}</p>")

    def show_current(self):
        self.update_buttons()
        if self.job:
            return
        if self.ports.count() == 0:
            return self.report.setHtml(NO_ROBOT_HELP)
        port = self.current_port()
        info = self.info.get(port)
        if info is None:
            return self.report.setHtml(f"<p>Robot on <b>{port}</b>. Click <b>Check</b> to look at it.</p>")
        if isinstance(info, str):
            return self.say_error(info)
        self.report.setHtml(self.render(info))

    def render(self, i):
        rows = []

        def row(color, what, text):
            mark = {OK: "OK", WARN: "!", BAD: "X"}[color]
            rows.append(f"<tr><td><span style='background:{color}; color:white; font-weight:bold'>"
                        f"&nbsp;{mark}&nbsp;</span></td>"
                        f"<td><b>{what}</b></td><td>{text}</td></tr>")

        nick = self.window.settings["names"].get(i["NAME"])
        name = f"{i['NAME']}" + (f" ({html.escape(nick)})" if nick else "")
        gen1 = U.first_gen(i)
        row(OK, "Robot", name)
        row(WARN if gen1 else OK, "Controller",
            html.escape(i["MACHINE"]) + (" - <b>first-generation XRP</b>. The TETRIX robot code doesn't "
                                         "support this board yet (no color light, only 2 servo ports, the USER "
                                         "button is on another pin)." if gen1 else ""))
        row(OK, "Software", f"{html.escape(i['MPY'])}; XRPLib {html.escape(i.get('XRPLIB') or '?')}")
        row(OK if i.get("BLE") == "yes" else BAD, "Bluetooth files",
            "present" if i.get("BLE") == "yes" else "MISSING: the laptops can't connect. Open the robot once "
            "in the XRP website (it installs them).")
        files = i.get("FILES", "")
        if "tetrix_match.py" in files:
            row(OK, "TETRIX files", f"{html.escape(files.replace(',', ', '))}; board setting "
                                    f"<b>{html.escape(i.get('BOARD') or '?')}</b>")
        else:
            row(WARN, "TETRIX files", "not on this robot" + ("" if gen1 else
                                                              " (put them on with laptop\\update_robot.py)"))
        if i.get("PROFILE"):
            row(OK, "Robot info", "robot.json: " + html.escape(i["PROFILE"]))
        elif "tetrix_match.py" in files:
            row(WARN, "Robot info", "no robot.json yet: put the robot on the field in MPRobotics GameField and use "
                "Robots &gt; Robot info, or run the updater")
        launch = html.escape(i.get("LAUNCH", "?"))
        if U.runs_tetrix(i):
            row(OK, "Power-on program", f"{launch} - the TETRIX match program")
        else:
            ok, why = U.can_set_startup(i)
            row(WARN, "Power-on program", f"<b>{launch}</b> - not the TETRIX program. " +
                ("Click <b>Make TETRIX the start-up program</b> to change it." if ok else html.escape(why)))
        power = U.battery_text(i)
        if power:
            row(WARN if "OFF" in power else OK, "Power", html.escape(power))
        others = i.get("ROOTPY", "")
        if others:
            row(OK, "Other programs", html.escape(others.replace(",", ", ")))
        connected = i["NAME"] in self.window.links and self.window.links[i["NAME"]].connected
        note = ("<p><i>The check stopped the robot's program. Click <b>Restart robot</b> (or press its RESET "
                "button) to run its power-on program again.</i></p>")
        if connected:
            note += ("<p><i>This robot is on the field: it reconnects after it restarts.</i></p>")
        return f"<table cellpadding='5'>{''.join(rows)}</table>{note}"

    def closeEvent(self, e):
        self.timer.stop()
        self.pool.shutdown(wait=False)
        super().closeEvent(e)
