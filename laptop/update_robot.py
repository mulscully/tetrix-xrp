"""
Update a robot over USB with the current robot files.

    python laptop\\update_robot.py            (finds the robot on USB by itself)
    python laptop\\update_robot.py --board V1  (a robot not in ROBOT_BOARDS below)
    python laptop\\update_robot.py --set-launcher   (also make it run tetrix_match.py at power-on)
    python laptop\\update_robot.py --check   (only look at the robot; changes nothing)
    python laptop\\update_robot.py --new-student-file   (also replace the robot's tetrix_match.py)

Finds both XRP generations on USB. A first-generation XRP (Beta, RP2040) is shown but never
updated: the robot code doesn't support that board yet.

What it does, in order:
  1. Finds the XRP on USB and reads its Bluetooth name (XRP-xxxxx).
  2. Backs up its main.py and tetrix files to backup/robot-<name>-<date-time>/.
  3. Makes sure the robot has its own info file /robot.json (board, nickname, normal power).
     An existing robot.json is kept as it is (change it in MPRobotics GameField: Robots > Robot info).
     A new one is made from ROBOT_BOARDS, the nicknames in laptop/robots.json and SUPPLY_NORMAL.
  4. Copies robot/tetrix.py and robot/tetrix_engine.py (the library). The student file
     robot/tetrix_match.py is copied only if the robot has none yet, or with --new-student-file
     (then the student's old file is only in the backup). This keeps students' code and the
     servo controls the web page wrote into teleop().
  5. Checks that the robot's power-on launcher (main.py) runs tetrix_match.py.
  6. Restarts the robot and waits for "Waiting for START".

Close the XRP website first: it holds the USB port.
Needs: pip install mpremote pyserial
"""

import argparse
import datetime
import json
import os
import re
import subprocess
import sys
import time

import serial
from serial.tools import list_ports

# Which board each robot has. Add new robots here.
ROBOT_BOARDS = {
    "XRP-220ec": "V2",    # TETRIX, V2 wiring
    "XRP-4a615": "V1",    # TETRIX, V1 adapter board
    "XRP-313a5": "XRP",   # stock XRP kit
    "XRP-46d22": "XRP",   # stock XRP kit (added 2026-12-08)
    "XRP-e53b8": "XRP",   # stock XRP kit (added 2026-12-08, MicroPython 1.29)
}

# TETRIX robots: the XRP's normal supply volts from its converter (measured 2026-12-09)
SUPPLY_NORMAL = {"XRP-220ec": 9.5, "XRP-4a615": 5.3}
POWER_INPUT = {"XRP-220ec": "9V", "XRP-4a615": "5V"}   # converters; others: 4 AA batteries
NICKNAMES_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "robots.json")

# Runs ON the robot: point the website's launcher (/main.py) at /tetrix_match.py.
# The launcher holds exactly one open('<file>', mode='r') and one compile(code, '<file>', 'exec').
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

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROBOT_DIR = os.path.join(ROOT, "robot")
# USB IDs an XRP shows up with. The first-generation XRP (the "XRP Controller (Beta)", RP2040)
# runs plain MicroPython and shows the generic Raspberry Pi MicroPython ID (seen 2026-12-09 on
# XRP-3862e), so other MicroPython boards look the same: check_robot() makes sure it's an XRP.
XRP_USB_IDS = {(0x1B4F, 0x0046): "SparkFun XRP Controller",
               (0x2E8A, 0x0005): "MicroPython board (first-generation XRP Beta uses this ID)"}

# Runs ON the robot (read only): what kind of board, MicroPython, and the power-on program.
INFO = r"""
import os, sys
print('MACHINE=' + os.uname().machine)
print('MPY=' + sys.version.split(';')[-1].strip())
try:
    s = open('/main.py').read()
    i = s.find("open('")
    print('LAUNCH=' + (s[i + 6:s.find("'", i + 6)] if i >= 0 else '?'))
except OSError:
    print('LAUNCH=(no main.py)')
print('FILES=' + ','.join(f for f in os.listdir('/') if f.startswith('tetrix')))
"""


def mpremote(port, *args, check=True):
    out = subprocess.run([sys.executable, "-m", "mpremote", "connect", port, *args],
                         capture_output=True, text=True, timeout=120)
    if check and out.returncode != 0:
        raise SystemExit(f"mpremote failed: {out.stderr.strip() or out.stdout.strip()}")
    return out.stdout


def wake(port):
    """Stop whatever the robot is running so mpremote can talk to it. Some programs (the XRP
    examples, a busy match program) don't let go on mpremote's own first try; a few Ctrl-C
    presses with short pauses get the robot to its >>> prompt (seen 2026-12-08)."""
    for attempt in range(3):
        try:
            s = serial.Serial(port, 115200, timeout=0.3)
        except serial.SerialException:
            raise SystemExit(f"Can't open {port}: close the XRP website or any other program using the robot's USB.")
        for _ in range(3):
            s.write(b"\x03")
            time.sleep(0.2)
        s.write(b"\r\n")
        time.sleep(0.4)
        seen = s.read(400)
        s.close()
        if b">>>" in seen:
            return
        time.sleep(1)
    print("Note: the robot didn't show its >>> prompt; trying anyway.")


def find_port():
    ports = [p.device for p in list_ports.comports() if (p.vid, p.pid) in XRP_USB_IDS]
    if not ports:
        raise SystemExit("No XRP found on USB. Plug one in (and close the XRP website).")
    if len(ports) > 1:
        raise SystemExit(f"More than one XRP on USB ({', '.join(ports)}). Plug in one at a time.")
    return ports[0]


def check_robot(port):
    """Read-only look at the robot: {'MACHINE','MPY','LAUNCH','FILES'}."""
    out = mpremote(port, "exec", INFO)
    info = dict(l.split("=", 1) for l in out.splitlines() if "=" in l)
    if "XRP" not in info.get("MACHINE", ""):
        raise SystemExit(f"The board on {port} is not an XRP ({info.get('MACHINE', '?')}). Nothing was changed.")
    return info


def restart_and_wait(port, seconds=20):
    """Hard-reset over USB, then read the robot's output until it waits for START."""
    s = serial.Serial(port, 115200, timeout=0.2)
    s.write(b"\x03\x03"); time.sleep(0.3)
    s.write(b"\x01"); time.sleep(0.2)
    s.write(b"import machine; machine.reset()\x04")
    s.close()
    time.sleep(2.5)
    text, end = "", time.time() + seconds
    while time.time() < end:
        try:
            s = serial.Serial(port, 115200, timeout=0.2)
            break
        except serial.SerialException:
            time.sleep(0.5)
    else:
        return "(could not reopen the USB port)"
    while time.time() < end and "Waiting for START" not in text and "Error" not in text:
        text += s.read(500).decode(errors="replace")
    s.close()
    return text


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--board", choices=["V1", "V2", "XRP"], help="board, if the robot is not in ROBOT_BOARDS")
    ap.add_argument("--set-launcher", action="store_true",
                    help="make the robot run tetrix_match.py at power-on (replaces whatever the XRP website "
                         "last set; the old main.py is in the backup)")
    ap.add_argument("--new-student-file", action="store_true",
                    help="also replace the robot's tetrix_match.py with the blank template (students' code "
                         "on the robot is then only in the backup)")
    ap.add_argument("--check", action="store_true",
                    help="only look: name, board, MicroPython, power-on program. Changes nothing.")
    args = ap.parse_args()

    port = find_port()
    wake(port)
    name = mpremote(port, "exec",
                    "from machine import unique_id; print('XRP-' + ''.join(['{:02x}'.format(b) for b in unique_id()])[11:])"
                    ).strip().splitlines()[-1]
    info = check_robot(port)
    beta = "Beta" in info["MACHINE"] or "RP2040" in info["MACHINE"]
    if args.check or beta:
        print(f"Robot {name} on {port}")
        print(f"   board:       {info['MACHINE']}" + ("   <- first-generation XRP" if beta else ""))
        print(f"   MicroPython: {info['MPY']}")
        print(f"   power-on:    {info['LAUNCH']}")
        print(f"   our files:   {info['FILES'] or '(none)'}")
    if beta:
        # Not yet: the robot code needs changes for this board first (no color light, only 2 servo
        # ports, USER button on another pin; see HANDOFF.md). The teacher asked not to update one yet.
        raise SystemExit("This is a first-generation XRP (Beta). The TETRIX robot code doesn't support it yet, "
                         "so it was NOT updated. Nothing was changed.")
    if args.check:
        print("Check only: nothing was changed.")
        return
    listing = mpremote(port, "fs", "ls", ":")
    board = args.board or ROBOT_BOARDS.get(name)
    if not board and " robot.json" not in listing:
        raise SystemExit(f"{name} is not in ROBOT_BOARDS and has no robot.json. Run again with --board V1, V2 or XRP.")
    print(f"Robot {name} on {port}" + (f", board {board}" if board else " (board from its robot.json)"))

    # 1. back up
    stamp = datetime.datetime.now().strftime("%Y-%m-%d-%H%M")
    backup = os.path.join(ROOT, "backup", f"robot-{name}-{stamp}")
    os.makedirs(backup, exist_ok=True)
    for f in ("main.py", "tetrix.py", "tetrix_engine.py", "tetrix_match.py", "robot.json"):
        if f" {f}" in listing:
            mpremote(port, "fs", "cp", f":{f}", os.path.join(backup, f))
    print("Backed up to", os.path.relpath(backup, ROOT))

    # 2. robot.json: the robot's own info (written BEFORE the new files, which read the board from it)
    if " robot.json" in listing:
        with open(os.path.join(backup, "robot.json"), encoding="utf-8") as fh:
            profile = json.load(fh)
        print("robot.json already on the robot (kept):", profile)
        if args.board and profile.get("board") != args.board:
            print(f"   NOTE: --board {args.board} differs; change it in MPRobotics GameField (Robots > Robot info).")
    else:
        try:
            with open(NICKNAMES_FILE, encoding="utf-8") as fh:
                nick = json.load(fh).get("names", {}).get(name, "")
        except (OSError, ValueError):
            nick = ""
        profile = {"board": board}
        if nick:
            profile["nickname"] = nick[:12]
        profile["power_input"] = POWER_INPUT.get(name, "AA" if board == "XRP" else "9V")
        if name in SUPPLY_NORMAL and profile["power_input"] != "AA":
            profile["power_normal"] = SUPPLY_NORMAL[name]
        tmp = os.path.join(backup, "_new_robot.json")
        with open(tmp, "w", encoding="utf-8", newline="\n") as fh:
            json.dump(profile, fh)
        mpremote(port, "fs", "cp", tmp, ":robot.json")
        os.remove(tmp)
        print("Made robot.json:", profile)

    # 3. the student file: unchanged from robot/tetrix_match.py (it no longer names the board)
    with open(os.path.join(ROBOT_DIR, "tetrix_match.py"), encoding="utf-8") as fh:
        student = fh.read()
    if not re.search(r'run_match\(autonomous, teleop(, board="(V1|V2|XRP)")?\)\s*$', student):
        raise SystemExit("robot/tetrix_match.py: its last line should be run_match(autonomous, teleop)")

    # 4. copy
    mpremote(port, "fs", "cp", os.path.join(ROBOT_DIR, "tetrix.py"), ":tetrix.py",
             "+", "fs", "cp", os.path.join(ROBOT_DIR, "tetrix_engine.py"), ":tetrix_engine.py")
    if args.new_student_file or " tetrix_match.py" not in listing:
        mpremote(port, "fs", "cp", os.path.join(ROBOT_DIR, "tetrix_match.py"), ":tetrix_match.py")
        print("Copied tetrix.py, tetrix_engine.py, tetrix_match.py (the blank student file)")
    else:
        print("Copied tetrix.py, tetrix_engine.py. Kept the robot's own tetrix_match.py "
              "(--new-student-file replaces it).")

    # 5. launcher
    launcher = mpremote(port, "exec", "print(open('/main.py').read())", check=False)
    if "tetrix_match.py" in launcher:
        print("Power-on launcher runs tetrix_match.py: OK")
    else:
        opened = [l.strip() for l in launcher.splitlines() if "open(" in l and "isrunning" not in l]
        if args.set_launcher:
            result = mpremote(port, "exec", REPOINT).strip().splitlines()[-1]
            check = mpremote(port, "exec", "print(open('/main.py').read())", check=False)
            if result == "REPOINTED" and "tetrix_match.py" in check:
                print("Power-on launcher was", opened, "-> now runs tetrix_match.py (old main.py in the backup)")
            else:
                print("WARNING: could not repoint the launcher:", opened or "?")
                print("         Open tetrix_match.py in the XRP website (signed out) and press Run once.")
        else:
            print("WARNING: the power-on launcher does NOT run tetrix_match.py:", opened or "?")
            print("         Run again with --set-launcher, or open tetrix_match.py in the XRP website")
            print("         (signed out) and press Run once.")

    # 6. restart
    print("Restarting (keep the robot still while the gyro calibrates)...")
    out = restart_and_wait(port)
    for line in out.splitlines():
        if line.strip() and not line.startswith(("MicroPython", "Type ")):
            print("   ", line.strip())
    print("DONE:", name, "is ready." if "Waiting for START" in out else "check the output above.")


if __name__ == "__main__":
    main()
