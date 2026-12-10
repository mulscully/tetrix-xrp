"""
USB robot check (Diagnostics menu): find XRPs on USB, look at one without changing it, and
(only when asked) make tetrix_match.py its power-on program or restart it.

Talks to MicroPython's "raw REPL" over the serial port itself (pyserial), so the packaged app
needs no Python or mpremote. Every function here is blocking: the app runs them in a thread.
"""

import datetime
import os
import time

import serial
from serial.tools import list_ports

# USB IDs an XRP shows up with (same as laptop/update_robot.py)
XRP_USB_IDS = {(0x1B4F, 0x0046): "SparkFun XRP Controller",
               (0x2E8A, 0x0005): "MicroPython board (first-generation XRP Beta uses this ID)"}

# Runs on the robot, read only. One KEY=value per line.
INFO = r"""
import os, sys, machine
from machine import Pin
def out(k, v):
    print(k + '=' + str(v))
out('NAME', 'XRP-' + ''.join(['{:02x}'.format(b) for b in machine.unique_id()])[11:])
out('MACHINE', os.uname().machine)
out('MPY', sys.version.split(';')[-1].strip())
root = os.listdir('/')
out('FILES', ','.join(f for f in root if f.startswith('tetrix')))
out('ROOTPY', ','.join(f for f in root if f.endswith('.py') and f != 'main.py' and not f.startswith('tetrix')))
try:
    s = open('/main.py').read()
    i = s.find("open('")
    out('LAUNCH', s[i + 6:s.find("'", i + 6)] if i >= 0 else '?')
except OSError:
    out('LAUNCH', '(none)')
try:
    s = [l for l in open('/tetrix_match.py').read().split(chr(10)) if l.startswith('run_match(')]
    s = s[-1] if s else ''
    i = s.find('board="')
    if i >= 0:
        out('BOARD', s[i + 7:s.find('"', i + 7)])
    else:
        try:
            import json
            out('BOARD', json.load(open('/robot.json')).get('board', '?'))
        except Exception:
            out('BOARD', '?')
except OSError:
    out('BOARD', '')
try:
    s = open('/lib/XRPLib/version.py').read()
    out('XRPLIB', s.split("'")[1] if "'" in s else s.strip())
except Exception:
    out('XRPLIB', '')
try:
    from machine import ADC
    a = ADC(Pin('BOARD_VIN_MEASURE'))
    out('VIN', sum(a.read_u16() for _ in range(8)) // 8)
except Exception:
    out('VIN', '')
out('BLE', 'yes' if 'ble' in os.listdir('/lib') else 'no')
try:
    out('PROFILE', open('/robot.json').read().strip().replace(chr(10), ' '))
except OSError:
    out('PROFILE', '')
"""

# Runs on the robot: point the XRP website's launcher (/main.py) at /tetrix_match.py
# (same as update_robot.py --set-launcher).
REPOINT = r"""
import re
s = open('/main.py').read()
t = re.sub(r"open\('[^']*', mode='r'\)", "open('/tetrix_match.py', mode='r')", s)
t = re.sub(r"compile\(code, '[^']*', 'exec'\)", "compile(code, 'tetrix_match.py', 'exec')", t)
if t != s and "open('/tetrix_match.py'" in t:
    with open('/main.py', 'w') as f:
        f.write(t)
    print('REPOINTED')
else:
    print('UNCHANGED')
"""


class RobotError(Exception):
    """A problem explained in plain words for the teacher."""


def find_ports():
    """[(port, description, is_xrp_id)] for every serial port, XRP-looking ones first."""
    found = []
    for p in list_ports.comports():
        if p.vid is None:
            continue                                   # Bluetooth / built-in ports
        known = XRP_USB_IDS.get((p.vid, p.pid))
        desc = known or f"other USB serial device ({p.vid:04X}:{p.pid:04X})"
        found.append((p.device, desc, known is not None))
    return sorted(found, key=lambda f: (not f[2], f[0]))


class RawRepl:
    """Just enough of MicroPython's raw REPL to run short programs and read what they print."""

    def __init__(self, port):
        try:
            self.s = serial.Serial(port, 115200, timeout=0.1)
        except serial.SerialException as e:
            text = str(e)
            if "denied" in text.lower() or "PermissionError" in text or "busy" in text.lower():
                raise RobotError(f"{port} is busy: another program has the robot's USB open. Close the XRP "
                                 "website (or its browser tab), the XRP software, Thonny, or another copy "
                                 "of this check, then try again.")
            raise RobotError(f"Can't open {port}: {text}")

    def close(self):
        try:
            self.s.close()
        except Exception:
            pass

    def _read_until(self, marker, seconds):
        data, end = b"", time.time() + seconds
        while time.time() < end:
            chunk = self.s.read(256)
            if chunk:
                data += chunk
                if data.endswith(marker) or marker in data:
                    return data
        raise TimeoutError(data)

    def stop_program(self, seconds=8.0):
        """Ctrl-C until the >>> prompt shows (stops whatever the robot runs). False if it never did."""
        end = time.time() + seconds
        while time.time() < end:
            for _ in range(3):
                self.s.write(b"\r\x03")
                time.sleep(0.15)
            self.s.write(b"\r\n")
            time.sleep(0.3)
            if b">>>" in self.s.read(2000):
                return True
            time.sleep(0.5)
        return False

    def run(self, code, seconds=6.0):
        """Run code in raw REPL; return what it printed. Raises RobotError on a robot-side error."""
        self.s.reset_input_buffer()
        self.s.write(b"\r\x01")                                       # enter raw REPL
        try:
            self._read_until(b"raw REPL; CTRL-B to exit\r\n>", 3)
        except TimeoutError:
            raise RobotError("The robot didn't switch to its program-loading mode. Unplug it, plug it "
                             "back in, and check again.")
        data = code.encode()
        for i in range(0, len(data), 256):
            self.s.write(data[i:i + 256])
            time.sleep(0.01)
        self.s.write(b"\x04")
        try:
            reply = self._read_until(b"\x04>", seconds)
        except TimeoutError as e:
            raise RobotError("The robot stopped answering in the middle of the check.") from e
        finally:
            self.s.write(b"\x02")                                     # back to the normal >>> prompt
        reply = reply.decode(errors="replace")
        if not reply.startswith("OK"):
            raise RobotError("The robot didn't accept the check program.")
        out, _, rest = reply[2:].partition("\x04")
        err = rest.split("\x04")[0]
        if err.strip():
            raise RobotError("The robot reported an error: " + err.strip().splitlines()[-1])
        return out


def inspect(port):
    """Stop the robot's program, read what it is, then restart the robot so its power-on
    program runs again (even if reading failed). Changes nothing on the robot.
    Returns a dict of the INFO keys."""
    r = RawRepl(port)
    stopped = False
    try:
        stopped = r.stop_program()
        if not stopped:
            raise RobotError("The robot didn't answer. Its program may not stop for the laptop (some XRP "
                             "examples don't). Press the robot's RESET button, then click Check again "
                             "within a second or two. If it still doesn't answer, try another USB cable "
                             "(some cables only charge).")
        out = r.run(INFO)
    finally:
        r.close()
        if stopped:
            # never leave the robot sitting stopped: it would still take Bluetooth
            # connections (the XRP's own Bluetooth) but never answer the field app
            try:
                restart(port)
            except Exception:
                pass
    info = {}
    for line in out.splitlines():
        if "=" in line:
            k, v = line.split("=", 1)
            info[k.strip()] = v.strip()
    if "XRP" not in info.get("MACHINE", ""):
        raise RobotError(f"This board isn't an XRP ({info.get('MACHINE', '?')}).")
    return info


def first_gen(info):
    m = info.get("MACHINE", "")
    return "Beta" in m or "RP2040" in m


def runs_tetrix(info):
    return "tetrix_match.py" in info.get("LAUNCH", "")


def can_set_startup(info):
    """(ok, reason) for the 'make TETRIX the start-up program' button."""
    if runs_tetrix(info):
        return False, "It already runs the TETRIX program at power-on."
    if first_gen(info):
        return False, "First-generation XRP: the TETRIX robot code doesn't support it yet."
    if "tetrix_match.py" not in info.get("FILES", ""):
        return False, "The TETRIX files aren't on this robot yet (use the updater first)."
    if info.get("LAUNCH") == "(none)":
        return False, "This robot has no XRP launcher (main.py). Open any program in the XRP website once."
    return True, ""


def set_startup(port, backup_dir):
    """Back up /main.py into backup_dir, then point it at /tetrix_match.py. Returns the backup path."""
    r = RawRepl(port)
    try:
        if not r.stop_program():
            raise RobotError("The robot didn't answer. Press RESET on the robot and try again.")
        name = r.run("import machine\nprint('XRP-' + ''.join(['{:02x}'.format(b) for b in machine.unique_id()])[11:])").strip()
        old = r.run("print(open('/main.py').read(), end='')")
        stamp = datetime.datetime.now().strftime("%Y-%m-%d-%H%M%S")
        folder = os.path.join(backup_dir, f"robot-{name}-{stamp}")
        os.makedirs(folder, exist_ok=True)
        path = os.path.join(folder, "main.py")
        with open(path, "w", encoding="utf-8", newline="") as f:
            f.write(old)
        result = r.run(REPOINT).strip()
        check = r.run("print(open('/main.py').read())")
    finally:
        r.close()
    if "tetrix_match.py" not in check:
        raise RobotError(f"Couldn't change the start-up program ({result}). The old main.py is in {folder}.")
    return path


def restart(port):
    """Restart the robot (it runs its power-on program again)."""
    r = RawRepl(port)
    try:
        r.stop_program(3)
        r.s.write(b"\r\x01")
        time.sleep(0.2)
        r.s.write(b"import machine\nmachine.reset()\x04")
        time.sleep(0.3)
    finally:
        r.close()


def battery_text(info):
    raw = info.get("VIN", "")
    if not raw.isdigit():
        return None
    import protocol as P
    raw = int(raw)
    if raw < P.BATT_SWITCH_OFF_COUNTS:
        return "power switch OFF (running on USB power)"
    return f"{raw * P.BATT_VOLTS_PER_COUNT:.2f} V at the XRP's power input"
