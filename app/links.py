"""
Bluetooth: finding robots and talking to each one.

RobotLink is the field program's proven sender (laptop/field_controller.py, Slot.run):
one asyncio task per robot, queued commands first, then the gamepad line as fast as the
robot acknowledges (~8 a second each, also with 3 robots at once).
Demo* classes pretend, so the app can be tried without robots (--demo).
"""

import asyncio
import time

from protocol import (VERSION, BATT_VOLTS_PER_COUNT, NICK_MAX, NUS_RX_UUID, NUS_TX_UUID, PAD_BUTTONS, empty_pad,
                      link_health, pad_line)


# ---------------------------------------------------------------- finding robots
class RobotScanner:
    """Listens for robots advertising as XRP-xxxxx. found: name -> (rssi, last seen, device).
    nicks: name -> the nickname a robot announces in its advertisement (newer robot code)."""

    def __init__(self):
        self.found = {}
        self.nicks = {}
        self._scanner = None
        self.error = None

    async def start(self):
        from bleak import BleakScanner

        def heard(device, adv):
            name = adv.local_name or device.name or ""
            if name.startswith("XRP-"):
                self.found[name] = (adv.rssi, time.monotonic(), device)
                nick = announced_nick(adv.manufacturer_data)
                if nick:
                    self.nicks[name] = nick
        try:
            self._scanner = BleakScanner(detection_callback=heard)
            await self._scanner.start()
        except Exception as e:                       # Bluetooth off, no adapter...
            self.error = str(e)

    async def stop(self):
        if self._scanner:
            try:
                await self._scanner.stop()
            except Exception:
                pass

    def device(self, name):
        return self.found.get(name, (None, 0, None))[2]


def announced_nick(manufacturer_data):
    """The nickname in a robot's advertisement: company 0xFFFF, then "N" + nickname."""
    data = (manufacturer_data or {}).get(0xFFFF, b"")
    if data[:1] == b"N":
        nick = bytes(data[1:]).decode(errors="ignore").strip()
        return nick[:NICK_MAX] or None
    return None


class DemoScanner:
    """Pretend robots (--demo). Two of them announce nicknames, like the newest robot code."""

    NICKS = {"XRP-46d22": "Red XRP", "XRP-313a5": "Green XRP"}

    NAMES = ["XRP-220ec", "XRP-4a615", "XRP-313a5", "XRP-46d22", "XRP-e53b8"]

    def __init__(self):
        self.found = {}
        self.nicks = dict(self.NICKS)
        self.error = None

    async def start(self):
        for i, n in enumerate(self.NAMES):
            self.found[n] = (-50 - 8 * i, time.monotonic(), n)
        asyncio.ensure_future(self._keep_fresh())

    async def _keep_fresh(self):
        while True:
            await asyncio.sleep(1)
            for i, n in enumerate(self.NAMES):
                self.found[n] = (-50 - 8 * i, time.monotonic(), n)

    async def stop(self):
        pass

    def device(self, name):
        return name if name in self.found else None


# ---------------------------------------------------------------- one robot
class RobotLink:
    """The connection to one robot on the field."""

    def __init__(self, name, scanner):
        self.name, self.scanner = name, scanner
        self.pad = empty_pad()
        self.latched = set()         # buttons pressed since the last line went out
        self.live = False            # True: real gamepad values go out; False: centered
        self.commands = []           # sent (one write each) before the next gamepad line
        self.connected = False
        self.status = "Waiting to connect"
        self.state = "?"             # robot's STATE: WAITING / AUTO / TELEOP
        self.auto_end = None         # when the robot says its autonomous ends (time.monotonic)
        self.error = None            # "AUTO" / "TELEOP" after student code crashed
        self.sent = []
        self.rx = ""
        self.task = None
        self.stop = False
        self.on_connect = []         # lines sent first on every (re)connect, e.g. COLOR and MODE
        self.last_heard = None       # time.monotonic() of the robot's last message
        self.batt_raw = None         # last BATT report: raw ADC count ...
        self.board = None            # ... and the robot's board ("V2", "V1", "XRP")
        # Robot info from its robot.json (I,... lines right after connecting)
        self.info = {}               # "board", "nick", "pwr", "restart"
        self.info_state = None       # "reading" / "done" / "none" (no robot.json) / "old" (robot code too old)
        self.info_since = 0.0
        self.heard_any = False       # any line from the robot since connecting

    INFO_WAIT = 10.0                 # no I,... line this long after connecting = older robot code (real robots: first line ~0.3 s, all ~4 s)

    def info_status(self):
        if self.info_state == "reading" and not self.info and time.monotonic() - self.info_since > self.INFO_WAIT:
            # nothing at all from the robot = its program isn't running; status lines but no info = old code
            self.info_state = "old" if self.heard_any else "silent"
        if self.info_state == "silent" and self.heard_any:
            self.info_state = "old"
        return self.info_state

    def ask_info(self):
        self.info, self.info_state, self.info_since = {}, "reading", time.monotonic()
        self.queue("I?\n")

    def save_info(self, nick=None, board=None, pwr=None, inp=None):
        """Send changed robot info; the robot writes its robot.json and sends the info back."""
        if nick is not None:
            self.queue(f"S,n,{nick[:NICK_MAX]}\n")
        if board is not None:
            self.queue(f"S,b,{board}\n")
        if inp is not None:
            self.queue(f"S,i,{inp}\n")
        if pwr is not None:
            self.queue(f"S,p,{pwr:.2f}\n" if pwr else "S,p,\n")
        self.info, self.info_state, self.info_since = {}, "reading", time.monotonic()
        self.queue("S,save\n")

    # --- used by the app
    def start(self):
        self.task = asyncio.ensure_future(self.run())

    def queue(self, text):
        self.commands.append(text)

    def set_pad(self, pad):
        self.pad = pad
        for b in PAD_BUTTONS:
            if pad[b]:
                self.latched.add(b)   # a tap between two lines is still sent once

    def health(self):
        """0..4 bars, or None when not connected."""
        if not self.connected:
            return None
        quiet = time.monotonic() - self.last_heard if self.last_heard else 99
        return link_health(self.rate(), quiet)

    def rate(self):
        now = time.monotonic()
        self.sent = [t for t in self.sent if now - t < 2.0]
        return len(self.sent) / 2.0

    def heard(self, _sender, data):
        self.rx += data.decode(errors="ignore")
        *lines, self.rx = self.rx.split("\n")
        for line in lines:
            line = line.strip()
            if line:
                self.last_heard = time.monotonic()
                self.heard_any = True
            if line.startswith("I,"):
                self._info_line(line)
            elif line.startswith("BATT,"):
                parts = line.split(",")
                if len(parts) > 1 and parts[1].isdigit():
                    self.batt_raw = int(parts[1])
                    self.board = parts[2] if len(parts) > 2 else self.board
            elif line.startswith("STATE,"):
                parts = line.split(",")
                self.state = parts[1]
                if self.state == "AUTO" and len(parts) > 2 and parts[2].isdigit():
                    self.auto_end = time.monotonic() + int(parts[2]) / 1000
            elif line.startswith("ERR,"):
                self.error = line.split(",")[1]

    def _info_line(self, line):
        parts = line.split(",", 2)
        key = parts[1] if len(parts) > 1 else ""
        value = parts[2] if len(parts) > 2 else ""
        if self.info_state != "reading":           # robot sent it on its own (e.g. after a reconnect)
            self.info, self.info_state = {}, "reading"
        if key == "b":
            self.info["board"] = self.board = value
        elif key == "v":
            self.info["ver"] = value
        elif key == "n":
            self.info["nick"] = value
        elif key == "i":
            self.info["input"] = value
        elif key == "p":
            try:
                self.info["pwr"] = float(value)
            except ValueError:
                pass
        elif key == "r":
            self.info["restart"] = value or True
        elif key == "e":
            self.info_state = "done"
        elif key == "none":
            self.info_state = "none"

    def _next_line(self):
        pad = dict(self.pad)
        for b in self.latched:
            pad[b] = True
        self.latched.clear()
        return pad_line(pad if self.live else empty_pad())

    async def run(self):
        from bleak import BleakClient
        while not self.stop:
            self.connected, self.state = False, "?"
            device = self.scanner.device(self.name)
            if device is None:
                self.status = "Looking for it..."
                await asyncio.sleep(0.5)
                continue
            client = BleakClient(device)
            try:
                self.status = "Connecting..."
                await client.connect(timeout=10.0)
                self.rx = ""
                self.last_heard = time.monotonic()     # count from the moment it connected
                self.info, self.info_state, self.info_since = {}, "reading", time.monotonic()
                self.heard_any = False
                await client.start_notify(NUS_TX_UUID, self.heard)
                self.connected, self.status = True, "Connected"
                self.commands[:0] = list(self.on_connect)
                while client.is_connected and not self.stop:
                    while self.commands:     # one write each, so every write stays within 20 bytes
                        await client.write_gatt_char(NUS_RX_UUID, self.commands.pop(0).encode(), response=True)
                    await client.write_gatt_char(NUS_RX_UUID, self._next_line().encode(), response=True)
                    self.sent.append(time.monotonic())
                if not self.stop:
                    self.status = "Connection lost - reconnecting..."
            except asyncio.CancelledError:
                raise
            except Exception as e:
                self.status = f"Error: {e}"[:40]
                await asyncio.sleep(1)
            finally:
                self.connected = False
                if client.is_connected:
                    try:
                        await client.write_gatt_char(NUS_RX_UUID, b"STOP\nBYE\n", response=True)
                    except Exception:
                        pass   # the robot hangs up on BYE before answering: expected
                    try:
                        await client.disconnect()
                    except Exception:
                        pass

    async def close(self):
        self.stop = True
        if self.task:
            try:
                await asyncio.wait_for(self.task, timeout=4)
            except Exception:
                self.task.cancel()


class DemoLink(RobotLink):
    """A pretend robot: connects after a moment and follows START / RESET like a real one."""

    def __init__(self, name, scanner):
        super().__init__(name, scanner)
        self.log = []                # every line "sent", for tests
        self._auto_secs = 20
        # pretend robot.json: XRP-4a615 has none yet, to show the set-up path
        demo_files = {"XRP-220ec": {"board": "V2", "nickname": "DemoBot1", "power_input": "9V", "power_normal": 9.5},
                      "XRP-313a5": {"board": "XRP", "nickname": "Stocky1"},
                      "XRP-4a615": None}
        self._file = demo_files.get(name, {"board": "XRP"})
        self._running_board = (self._file or {}).get("board", "V2")
        self._pending = {}
        self._say = []               # robot -> laptop lines waiting to go out (one each 0.25 s)

    def _id_lines(self):
        out = [f"I,b,{self._running_board}", f"I,v,{VERSION}"]
        if self._file is None:
            return out + ["I,none"]
        if self._file.get("nickname"):
            out.append(f"I,n,{self._file['nickname']}")
        if self._file.get("power_input"):
            out.append(f"I,i,{self._file['power_input']}")
        if self._file.get("power_normal"):
            out.append(f"I,p,{self._file['power_normal']:.2f}")
        if self._file.get("board", self._running_board) != self._running_board:
            out.append(f"I,r,{self._file['board']}")
        return out + ["I,e"]

    async def run(self):
        self.status = "Connecting..."
        await asyncio.sleep(0.8)
        self.connected, self.status, self.state = True, "Connected", "WAITING"
        self.info, self.info_state, self.info_since = {}, "reading", time.monotonic()
        self.commands[:0] = list(self.on_connect)
        self._say = self._id_lines()
        # pretend battery: a stock XRP for names with "313a5"/"46d22"/"e53b8", else TETRIX V2
        stock = any(s in self.name for s in ("313a5", "46d22", "e53b8"))
        volts = 5.6 if stock else (5.3 if "4a615" in self.name else 9.5)   # 4a615 has a 5 V converter
        next_report = next_say = 0
        while not self.stop:
            now = time.monotonic()
            if self._say and now >= next_say and self.state == "WAITING":
                self.heard(None, (self._say.pop(0) + "\n").encode())
                next_say = now + 0.25
            elif now >= next_report:          # the real robots answer about once a second
                volts -= 0.01
                self.heard(None, f"BATT,{int(volts / BATT_VOLTS_PER_COUNT)},{'XRP' if stock else 'V2'}\n".encode())
                next_report = now + 1.0
            while self.commands:
                self._robot_hears(self.commands.pop(0))
            self.log.append(self._next_line())
            self.sent.append(time.monotonic())
            if self.state == "AUTO" and self.auto_end and time.monotonic() >= self.auto_end:
                self.state, self.auto_end = "TELEOP", None
            await asyncio.sleep(0.12)                   # ~8 lines a second, like the real robots
        self.connected = False

    def _robot_hears(self, text):
        for line in text.strip().split("\n"):
            self.log.append(line)
            if line.startswith("AUTO,"):
                self._auto_secs = int(line.split(",")[1])
            elif line == "START":
                if self._auto_secs > 0:
                    self.state, self.auto_end = "AUTO", time.monotonic() + self._auto_secs
                else:
                    self.state = "TELEOP"
            elif line == "RESET":
                self.state, self.auto_end = "WAITING", None
            elif line == "I?":
                self._say = self._id_lines()
            elif line == "S,save":
                if self._pending:
                    f = dict(self._file or {})
                    f.setdefault("board", self._running_board)
                    for k, v in self._pending.items():
                        if v in ("", None):
                            f.pop(k, None)
                        else:
                            f[k] = v
                    self._file, self._pending = f, {}
                self._say = self._id_lines()
            elif line.startswith("S,"):
                parts = line.split(",", 2)
                if len(parts) == 3:
                    key = {"b": "board", "n": "nickname", "p": "power_normal", "i": "power_input"}.get(parts[1])
                    if key == "power_normal":
                        self._pending[key] = float(parts[2]) if parts[2] else ""
                    elif key:
                        self._pending[key] = parts[2]
