"""
What the laptop says to the robots - the same messages as laptop/pc_controller.py and
laptop/field_controller.py, so the robots need no changes for this app.

Laptop -> robot (each write at most 20 bytes):
    P<12 hex><4 hex>   the whole gamepad (6 values -100..100, then 14 button bits)
    MODE,<1|2|3>       drive style      COLOR,<r>,<g>,<b>  field color for the status light
    AUTO,<seconds>     then START       RESET   STOP   BLINK   BYE
Robot -> laptop: STATE,WAITING | STATE,AUTO,<ms left> | STATE,TELEOP, and ERR,AUTO|TELEOP
"""

NUS_RX_UUID = "6e400002-b5a3-f393-e0a9-e50e24dcca9e"   # laptop -> robot (acknowledged writes only)
NUS_TX_UUID = "6e400003-b5a3-f393-e0a9-e50e24dcca9e"   # robot -> laptop (indications)

# Order must match AXES / BUTTONS in robot/tetrix_engine.py
PAD_AXES = ("left_x", "left_y", "right_x", "right_y", "left_trigger", "right_trigger")
PAD_BUTTONS = ("a", "b", "x", "y", "left_bumper", "right_bumper", "back", "start",
               "left_stick", "right_stick", "dpad_up", "dpad_down", "dpad_left", "dpad_right")

DRIVE_MODES = {1: "One stick", 2: "Two-stick arcade", 3: "Tank"}
DRIVE_HELP = {1: "Left stick drives and turns",
              2: "Left stick drives, right stick turns",
              3: "Left stick = left wheels, right stick = right wheels"}

SPOT_NAMES = ["Red", "Blue", "Green"]
SPOT_COLORS = ["#c83c3c", "#326ed2", "#3ca050"]            # on screen
LED_COLORS = [(255, 0, 0), (0, 40, 255), (0, 255, 0)]      # on the robot's status light

# Battery: the robot sends BATT,<raw ADC count 0-65535>,<board> every few seconds
# (robot/tetrix_engine.py). The app turns the count into volts here, so the scale can be
# corrected without reflashing the robots.
BATT_VOLTS_PER_COUNT = 14.0 / 65536         # XRP Controller: 14 V full scale (XRPLib board.py get_battery_voltage)
BATT_SWITCH_OFF_COUNTS = 3000               # below this the power switch is off (robot on USB power)
# board -> (full volts, empty volts) for the bar
BATT_RANGE = {"AA": (6.0, 4.4), "XRP": (6.0, 4.4),            # stock XRP: 4 AA cells straight into the board = real battery level
              # TETRIX robots: the XRP is fed by a step-down converter (~9 V; XRP-220ec read 9.52 V on
              # 2026-12-09), so this is the XRP's SUPPLY, not the 12 V battery. It stays ~9.5 V until the
              # battery is nearly flat, then drops. A real battery reading needs a divider on the board (V3 idea).
              "V2": (9.0, 8.0),
              "V1": (9.0, 8.0)}
SUPPLY_BOARDS = ("V1", "V2")                # shown as "XRP power", not as a battery level
# TETRIX robots' converters differ (XRP-220ec ~9.5 V, XRP-4a615 a 5 V converter = 5.3 V), so each
# robot's gauge is measured against its own normal level: the highest reading seen (saved in
# field_app_settings.json "supply_normal"). Full at normal; yellow once it is SUPPLY_WARN (5%) below normal,
# red at SUPPLY_LOW (8%) below: 9.5 V -> yellow 9.0, red 8.7; 5.3 V -> yellow 5.0, red 4.9.
SUPPLY_WARN = 0.05
SUPPLY_LOW = 0.08
SUPPLY_KNOWN = {"XRP-220ec": 9.5, "XRP-4a615": 5.3}   # measured 2026-12-09; others are learned


# The XRP's power input (robot.json "power_input"), separate from the board (motor wiring)
POWER_INPUTS = {"AA": "4 AA batteries (stock XRP battery pack)",
                "5V": "5 V converter (from the 12 V TETRIX battery)",
                "9V": "9 V converter (from the 12 V TETRIX battery)"}
POWER_NOMINAL = {"5V": 5.0, "9V": 9.0}


def is_supply(kind):
    """True for a converter (steady volts, compared with the normal level); False for AA batteries.
    Takes a power input ("AA", "5V", "9V") or, for robots without one saved, a board."""
    return kind in SUPPLY_BOARDS or kind in POWER_NOMINAL


def power_input(info, board):
    """The robot's power input: saved on the robot, else guessed from its board and normal power."""
    if info.get("input") in POWER_INPUTS:
        return info["input"]
    if board == "XRP" or board is None:
        return "AA"
    return "5V" if info.get("pwr") and info["pwr"] < 7 else "9V"

# Connection health (4 bars): controller updates reaching the robot per second, and how long
# since the robot last answered (it reports its state about once a second).
HEALTH_RATES = (6.0, 4.0, 2.0)              # 4 bars at 6/s or more, 3 at 4/s, 2 at 2/s, else 1
QUIET_WARN_SECONDS = 2.5                    # no answer this long: 1 bar
QUIET_LOST_SECONDS = 4.0                    # no answer this long: 0 bars (LOST)

# Robot info (robot.json on the robot), right after connecting, one line at a time:
VERSION = "0.10.0"             # the project's version (also VERSION, robot/tetrix_engine.py, web/index.html)
ROBOT_NEEDS = "0.10.0"         # robots older than this get a "please update" note


def version_tuple(v):
    try:
        return tuple(int(x) for x in str(v).split("."))
    except ValueError:
        return (0,)


#   robot -> laptop  I,b,<board>  I,v,<software version>  I,n,<nickname>  I,i,<AA|5V|9V>  I,p,<normal power volts>  I,r,<board> (restart to use
#                    the saved board)  I,e (end)  or  I,none (no robot.json yet)
#   laptop -> robot  I? (send it again)  S,n,<nick>  S,b,<board>  S,i,<input>  S,p,<volts>  S,save
NICK_MAX = 12

KEY_SPEED = 0.6          # arrow-key drive speed
DEADZONE = 0.10
TRIGGER_DEADZONE = 0.05
AUTO_SECONDS_RANGE = (1, 120)
GET_READY_SECONDS = 5    # autonomous turns red for its last seconds
PICKUP_SECONDS = 4       # "PICK UP CONTROLLERS" at the start of teleop
ROBOT_LIST_SECONDS = 6   # a robot leaves the list if not heard for this long


def link_health(rate, quiet_seconds):
    """0..4 bars from updates per second and seconds since the robot last answered."""
    if quiet_seconds > QUIET_LOST_SECONDS:
        return 0
    bars = 4 if rate >= HEALTH_RATES[0] else 3 if rate >= HEALTH_RATES[1] else 2 if rate >= HEALTH_RATES[2] else 1
    return 1 if quiet_seconds > QUIET_WARN_SECONDS else bars


def battery(raw, board, normal=None):
    """(volts, fraction 0..1, switch_off) from the robot's BATT report.
    normal: a TETRIX robot's usual supply volts (fraction 1.0 there; 0.5 = SUPPLY_WARN below,
    the green/yellow line; 0.2 = SUPPLY_LOW below, the yellow/red line)."""
    if raw is None:
        return None, None, False
    if raw < BATT_SWITCH_OFF_COUNTS:
        return 0.0, 0.0, True
    volts = raw * BATT_VOLTS_PER_COUNT
    if is_supply(board) and normal:
        drop = (normal - volts) / normal
        if drop <= SUPPLY_WARN:
            f = 1.0 - 0.5 * max(0.0, drop) / SUPPLY_WARN
        else:
            f = 0.5 - 0.3 * (drop - SUPPLY_WARN) / (SUPPLY_LOW - SUPPLY_WARN)
        return volts, max(0.0, min(1.0, f)), False
    full, empty = BATT_RANGE.get(board, BATT_RANGE["V2"])
    return volts, max(0.0, min(1.0, (volts - empty) / (full - empty))), False


def empty_pad():
    pad = {name: 0.0 for name in PAD_AXES}
    pad.update({name: False for name in PAD_BUTTONS})
    return pad


def pad_line(pad):
    """The 18-byte gamepad message: 'P' + 6 values + 4 button digits + newline."""
    out = "P"
    for name in PAD_AXES:
        n = int(round(max(-1.0, min(1.0, pad[name])) * 100))
        out += f"{n & 0xFF:02X}"
    bits = sum(1 << i for i, name in enumerate(PAD_BUTTONS) if pad[name])
    return out + f"{bits:04X}\n"


def apply_drive(pad, forward, turn, mode):
    """Put a forward/turn pair (the arrow keys) on the sticks this drive mode reads."""
    if mode == 1:
        pad["left_y"], pad["left_x"] = forward, turn
    elif mode == 3:
        pad["left_y"] = max(-1.0, min(1.0, forward + turn))
        pad["right_y"] = max(-1.0, min(1.0, forward - turn))
    else:
        pad["left_y"], pad["right_x"] = forward, turn


def color_line(spot):
    r, g, b = LED_COLORS[spot]
    return f"COLOR,{r},{g},{b}\n"


def clock(seconds):
    seconds = max(0, int(seconds))
    return f"{seconds // 60}:{seconds % 60:02d}"
