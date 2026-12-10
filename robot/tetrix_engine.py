# =====================================================================
#  TETRIX ROBOT - tetrix_engine.py  (the match engine, runs on the XRP)
#
#  STUDENTS: you never need to open or change this file.
#  Your code goes in tetrix_match.py. This file runs the match for it:
#  the Bluetooth link to the driver station laptop, the autonomous timer,
#  the safety stops, and the status light.
#
#  tetrix_match.py ends with:
#      run_match(autonomous, teleop, board="V2")
#
#  How a match works:
#  1. Power on -> the gyro calibrates. KEEP THE ROBOT STILL for 2 seconds.
#  2. The driver station laptop connects over Bluetooth (robot name XRP-xxxxx).
#  3. SPACE (or gamepad START) on the laptop starts the match.
#  4. AUTONOMOUS: autonomous(bot) runs by itself. It is stopped when time
#     runs out (the laptop's Settings screen sets the length, or turns it off).
#  5. TELEOP: teleop(bot, pad) is called about 10 times a second with the
#     gamepad's sticks and buttons in pad. If the laptop stops sending, the
#     drive motors stop and teleop() is not called until it comes back.
#  6. R (or the gamepad BACK button) on the laptop stops the match; the robot
#     waits for a new START.
#
#  If the student code crashes, the robot stops, the driver station shows
#  "robot code error", and the error is printed to the XRP website console.
# =====================================================================

from tetrix import TetrixBot
from machine import unique_id, Pin
import os
import sys
import time

# ---------------- TEACHER SETTINGS ----------------
WATCHDOG_MS = 500           # Stop if the laptop sends nothing for this long
SILENT_LAPTOP_MS = 10000    # Hang up on a laptop that has sent nothing for this long,
                            # so the robot shows up for other laptops again.
                            # The USER button on the XRP board does the same at once.

# Status light (like the light on an FRC robot). It always uses the RGB light
# on the XRP board (GPIO37).
# RGB_OUT_LEDS: how many NeoPixel (WS2812) LEDs are plugged into the XRP's RGB OUT
# (the V2 board's CN4 "RGB OUT"). RGB OUT is the data out of the board's own light,
# so those LEDs are the next ones in the same chain and show the same status.
# 1 = one extra RGB light (the teacher's plan, 2026-12-01). Writing to an LED that
# isn't there does no harm, so robots without one can keep 1.
RGB_OUT_LEDS = 1
# A strip on a DIFFERENT GPIO pin instead: set its data pin, e.g. 12, and how many
# LEDs it has. None = no separate strip.
STATUS_LIGHT_PIN = None
STATUS_LIGHT_LEDS = 8
# Battery report: every few seconds the robot tells the laptop the raw reading of the
# XRP board's battery-measure input (BATT,<0-65535>,<board>); the laptop app turns it
# into volts. None = don't report.
BATTERY_PIN = "BOARD_VIN_MEASURE"

# This robot's own info lives in /robot.json on the robot, so it travels with the robot to any
# laptop: {"board": "V1", "nickname": "BemoBot2", "power_normal": 5.3}
#   board        "V1", "V2" or "XRP" (used when run_match() names no board)
#   nickname     up to 12 letters, shown on the laptops
#   power_normal TETRIX robots: the XRP's normal supply volts (its converter, e.g. 9.5 or 5.3)
# The laptop app can read and change it over Bluetooth; the updater creates it.
PROFILE_FILE = "/robot.json"
NICK_MAX = 12

# The project's version (also in VERSION, the web page and MPRobotics GameField). The robot
# reports it (I,v,...) so a laptop can tell a robot with older software.
VERSION = "0.10.0"
SEND_GAP_MS = 250       # at least this long between two lines sent to the laptop


def load_profile():
    # The robot's info, {} for an empty file, or None if there is no file.
    try:
        import json
        with open(PROFILE_FILE) as f:
            p = json.load(f)
        return p if isinstance(p, dict) else {}
    except OSError:
        return None
    except ValueError:
        print("robot.json is damaged - ignoring it")
        return {}


def save_profile(p):
    import json
    with open(PROFILE_FILE, "w") as f:
        json.dump(p, f)
STATUS_COLOR = (255, 90, 0)    # Orange, like an FRC robot signal light
IDENTIFY_COLOR = (0, 90, 255)  # Blue blink when the laptop presses I


# =====================================================================
#  THE GAMEPAD (pad)
#
#  Sticks:   pad.left_x  pad.left_y  pad.right_x  pad.right_y   (-1.0 to 1.0)
#            y is + when the stick is pushed forward (up), x is + to the right
#  Triggers: pad.left_trigger  pad.right_trigger                  (0.0 to 1.0)
#  Buttons:  pad.a  pad.b  pad.x  pad.y  pad.left_bumper  pad.right_bumper
#            pad.dpad_up  pad.dpad_down  pad.dpad_left  pad.dpad_right
#            pad.left_stick  pad.right_stick  (pressing the stick down)
#            pad.back  pad.start      (True while held, False otherwise)
#  pad.was_pressed("a") is True only once each time the button goes down,
#  which is handy for "press once to toggle" mechanisms. pad.was_released("a")
#  is True once when it comes back up. Both also work for "left_trigger" and
#  "right_trigger" (pressed = more than half way).
#  pad.drive_mode is the drive style chosen on the driver station
#  (1 one stick, 2 two-stick arcade, 3 tank); bot.drive_pad(pad) follows it.
#
#  The laptop sends one 18-byte line about 10 times a second (Bluetooth limit):
#      P + 6 sticks/triggers (2 hex digits each, -100..100 as a signed byte)
#        + 4 hex digits of buttons (bit order = BUTTONS below) + newline
# =====================================================================
AXES = ("left_x", "left_y", "right_x", "right_y", "left_trigger", "right_trigger")
BUTTONS = ("a", "b", "x", "y", "left_bumper", "right_bumper", "back", "start",
           "left_stick", "right_stick", "dpad_up", "dpad_down", "dpad_left", "dpad_right")


class Pad:
    def __init__(self):
        self._bits = 0
        self._prev_bits = 0
        # Drive style chosen on the driver station (MODE,<n>), used by bot.drive_pad(pad):
        #   1 = one stick, 2 = two-stick arcade (left stick drives, right stick turns), 3 = tank
        self.drive_mode = 2
        self.clear()

    def set_mode(self, line):
        # "MODE,1" / "MODE,2" / "MODE,3" from the driver station
        try:
            m = int(line.split(",")[1])
        except (ValueError, IndexError):
            return
        if m in (1, 2, 3) and m != self.drive_mode:
            self.drive_mode = m
            print("Drive mode from the laptop:", ("", "one stick", "two-stick arcade", "tank")[m])

    def clear(self):
        # Everything centered and released (used when the laptop goes quiet).
        for name in AXES:
            setattr(self, name, 0.0)
        self._set_buttons(0)
        self._prev_bits = 0
        self._prev_trig = (0.0, 0.0)

    def _set_buttons(self, bits):
        self._prev_bits = self._bits
        self._bits = bits
        for i, name in enumerate(BUTTONS):
            setattr(self, name, bool(bits & (1 << i)))

    def _down(self, name):
        # (down now, down on the update before) - triggers count as down past half way
        if name in ("left_trigger", "right_trigger"):
            k = 0 if name == "left_trigger" else 1
            return getattr(self, name) > 0.5, self._prev_trig[k] > 0.5
        i = BUTTONS.index(name)
        return bool(self._bits & (1 << i)), bool(self._prev_bits & (1 << i))

    def was_pressed(self, name):
        # True only on the first update where the button (or trigger) is down.
        now, before = self._down(name)
        return now and not before

    def was_released(self, name):
        # True only on the first update after the button (or trigger) is let go.
        now, before = self._down(name)
        return before and not now

    def update(self, line):
        # Read one "P..." line from the laptop. Returns False if it is garbled.
        if len(line) != 17:
            return False
        try:
            values = []
            for i in range(6):
                v = int(line[1 + 2 * i:3 + 2 * i], 16)
                if v > 127:
                    v -= 256
                values.append(max(-1.0, min(1.0, v / 100)))
            bits = int(line[13:17], 16)
        except ValueError:
            return False
        self._prev_trig = (self.left_trigger, self.right_trigger)
        for name, v in zip(AXES, values):
            setattr(self, name, v)
        self._set_buttons(bits)
        return True

    def from_drive(self, turn, speed):
        # An older driver station sends DRIVE,<turn>,<speed>: put it where the
        # default arcade drive reads it.
        for name in AXES:
            setattr(self, name, 0.0)
        self.left_y = speed
        self.right_x = turn
        self._set_buttons(0)

    def __repr__(self):
        held = [n for n in BUTTONS if getattr(self, n)]
        return "Pad(LX %.2f LY %.2f RX %.2f RY %.2f LT %.2f RT %.2f %s)" % (
            self.left_x, self.left_y, self.right_x, self.right_y,
            self.left_trigger, self.right_trigger, " ".join(held) or "-")


def default_teleop(bot, pad):
    # Used when tetrix_match.py has no teleop(): drive the way the
    # driver station chose (one stick, two-stick arcade or tank).
    bot.drive_pad(pad)


# =====================================================================
#  BLUETOOTH LINK
#
#  The XRP software already runs a Bluetooth serial link (named XRP-xxxxx)
#  so the website can connect wirelessly. We borrow that same link for the
#  laptop instead of starting a second one, so the two never conflict and
#  the website's Bluetooth "Stop" still works.
# =====================================================================
class Link:
    def __init__(self, uart):
        self._uart = uart
        self._partial = b""
        self._last_adv = time.ticks_ms()
        self._last_rx = time.ticks_ms()
        self.last_send = time.ticks_add(time.ticks_ms(), -SEND_GAP_MS)

    def is_connected(self):
        return len(self._uart._connections) > 0

    def announce(self, nick):
        # Add the robot's nickname to its Bluetooth "I'm here" signal (the scan response), so
        # laptops can show it before connecting. No nickname = advertise exactly as the XRP
        # software does. The XRP library re-advertises itself (after a laptop leaves), so its
        # _advertise is replaced on this one object; any problem = back to the library's own.
        uart = self._uart
        if not hasattr(self, "_lib_advertise"):
            self._lib_advertise = uart._advertise
        nick = (nick or "").encode()[:24]
        if not nick:
            uart._advertise = self._lib_advertise
        else:
            # manufacturer data: company 0xFFFF (for testing/private use), then "N" + nickname
            data = b"\xff\xff" + b"N" + nick
            resp = bytes((len(data) + 1, 0xFF)) + data
            lib = self._lib_advertise

            def advertise(*args, **kwargs):
                try:
                    uart._ble.gap_advertise(500000, adv_data=uart._payload, resp_data=resp)
                except Exception:
                    lib(*args, **kwargs)
            uart._advertise = advertise
        if not self.is_connected():
            try:
                uart._advertise()
            except Exception:
                pass

    def heard(self):
        # Restart the "how long since the laptop said anything" timer.
        self._last_rx = time.ticks_ms()

    def silent_ms(self):
        return time.ticks_diff(time.ticks_ms(), self._last_rx)

    def drop(self):
        # Hang up on whoever is connected and start advertising right away.
        # Windows sometimes leaves a link half-open after the driver station
        # closes; the robot then thinks it is still connected and stays hidden.
        for conn in list(self._uart._connections):
            try:
                self._uart._ble.gap_disconnect(conn)
            except Exception:
                pass
        self._uart._connections.clear()
        self._last_adv = time.ticks_ms()
        try:
            self._uart._advertise()
        except Exception:
            pass

    def keep_advertising(self):
        # The XRP is supposed to start advertising again whenever a laptop
        # disconnects, but sometimes it doesn't, and then no laptop can find
        # the robot until it is restarted. So while nobody is connected,
        # restart advertising every 3 seconds.
        now = time.ticks_ms()
        if self.is_connected() or time.ticks_diff(now, self._last_adv) < 3000:
            return
        self._last_adv = now
        try:
            self._uart._advertise()
        except Exception:
            pass

    def read_lines(self):
        # Returns a list of complete text lines received since the last call.
        data = self._partial
        if self._uart.any():
            data += bytes(self._uart.read())
            self._last_rx = time.ticks_ms()
        parts = data.split(b"\n")
        self._partial = parts.pop()  # last piece has no "\n" yet
        if len(self._partial) > 200:  # garbage protection
            self._partial = b""
        lines = []
        for p in parts:
            try:
                s = p.decode().strip()
            except Exception:
                continue
            if s:
                lines.append(s)
        return lines

    def send(self, text):
        # Send a status line to the laptop (ignored if nobody is connected).
        # Keep lines short (20 bytes or less) so each fits one Bluetooth packet.
        # Sends go out one at a time; one sent right after another is often lost,
        # so keep at least SEND_GAP_MS between them.
        wait = SEND_GAP_MS - time.ticks_diff(time.ticks_ms(), self.last_send)
        if 0 < wait <= SEND_GAP_MS:
            time.sleep_ms(wait)
        try:
            self._uart.write((text + "\n").encode())
        except Exception:
            pass
        self.last_send = time.ticks_ms()


# ---------------- STATUS LIGHT ----------------
#   No laptop connected      -> short orange blip every 2 seconds (robot is on)
#   Laptop connected, ready  -> solid orange
#   Match running            -> orange flashing
#   Identify (connect or I)  -> fast blue blinking for 2.5 seconds
#   In the field program the laptop sends the robot's field color (COLOR,r,g,b):
#   that color replaces orange (solid / flashing) and the identify blink, until
#   the laptop disconnects (then it is orange again).
# Do NOT use the board's STAT LED (Pin("LED")): it is wired to the radio chip,
# and switching it stops Bluetooth advertising, so laptops can't find the robot.
class StatusLight:
    def __init__(self):
        self._pixels = []
        try:
            from neopixel import NeoPixel
            # the board's light + the LEDs chained on RGB OUT, written together
            self._pixels.append(NeoPixel(Pin.board.BOARD_NEOPIXEL, 1 + max(0, RGB_OUT_LEDS)))
            if STATUS_LIGHT_PIN is not None:
                self._pixels.append(NeoPixel(Pin(STATUS_LIGHT_PIN), STATUS_LIGHT_LEDS))
        except Exception as e:
            print("Status light not available:", e)
        self._shown = None
        self._identify_until = time.ticks_ms()
        self.field_color = None    # (r, g, b) from the field program, or None = orange

    def set_field_color(self, line):
        # "COLOR,255,0,0" from the field program; "COLOR,-" = back to orange
        parts = line.split(",")
        if len(parts) == 4:
            try:
                rgb = tuple(max(0, min(255, int(v))) for v in parts[1:])
            except ValueError:
                return
            if rgb != self.field_color:
                print("Field color from the laptop:", rgb)
            self.field_color = rgb
        else:
            self.field_color = None

    def identify(self):
        self._identify_until = time.ticks_add(time.ticks_ms(), 2500)

    def update(self, mode, connected):
        # mode: "WAITING", "AUTO" or "TELEOP". Call this often; it is cheap.
        now = time.ticks_ms()
        main = self.field_color or STATUS_COLOR
        if time.ticks_diff(self._identify_until, now) > 0:
            color = (self.field_color or IDENTIFY_COLOR) if (now // 150) % 2 == 0 else None
        elif not connected:
            color = main if now % 2000 < 120 else None
        elif mode == "WAITING":
            color = main
        else:
            color = main if (now // 250) % 2 == 0 else None
        self._show(color)

    def off(self):
        self._show(None)

    def _show(self, color):
        if color == self._shown:
            return
        self._shown = color
        rgb = color or (0, 0, 0)
        try:
            for np in self._pixels:
                for i in range(len(np)):
                    np[i] = rgb
                np.write()
        except Exception:
            pass


def _clamp(v):
    if v != v:  # NaN check
        return 0.0
    return max(-1.0, min(1.0, v))


def _report_error(where, e):
    # Print the full error for the XRP website console.
    print("\n!!! ERROR in your %s code - the robot stopped it:" % where)
    try:
        sys.print_exception(e)
    except AttributeError:   # regular Python (tests)
        import traceback
        traceback.print_exception(e)


# =====================================================================
#  THE MATCH
# =====================================================================
class Match:
    def __init__(self, autonomous, teleop, board, auto_seconds, wait_for_start):
        import ble.blerepl as xrp_ble   # already running if started by the XRP launcher
        self.autonomous = autonomous
        self.teleop = teleop or default_teleop
        self.wait_first = wait_for_start
        uid = "".join(["{:02x}".format(b) for b in unique_id()])
        print("Robot Bluetooth name:", "XRP-" + uid[11:])   # same formula the XRP software uses
        os.dupterm(None, 0)   # stop treating laptop data as REPL typing while we run
        self.light = StatusLight()
        # Board: the one named in tetrix_match.py's last line wins; else robot.json's; else V2
        self.profile = load_profile()
        if not board:
            board = (self.profile or {}).get("board") or "V2"
            print("SYSTEM: board from", "robot.json" if (self.profile or {}).get("board") else "the default")
        if board not in ("V1", "V2", "XRP"):
            print("SYSTEM: unknown board", board, "- using V2")
            board = "V2"
        print("SYSTEM: robot.json:", self.profile if self.profile is not None else "none yet (the laptop app can set it up)")
        self.id_out = []                # robot-info lines waiting to go to a laptop that just connected
        self.id_after_rx = False        # send them after the new laptop's first message
        self.id_new = {}                # changes from the laptop (S,...) waiting for S,save
        self.bot = TetrixBot(board)     # Gyro calibrates here - robot must be still
        self.link = Link(xrp_ble.uart)
        self.link.announce((self.profile or {}).get("nickname"))
        self.link.read_lines()          # clear anything left over
        self.pad = Pad()
        # "secs" = this match's autonomous length. The laptop can change it before
        # each match (AUTO,<seconds>; 0 = no autonomous).
        self.auto_secs = auto_seconds
        self.auto_start = 0
        self.auto_last_status = 0
        self.reset = False
        self.error = None               # "AUTO" or "TELEOP" after student code crashed
        self.err_turn = True
        self.was_connected = False
        try:                            # USER button (pressed = 0); named like XRPLib does
            self.user_button = Pin("BOARD_USER_BUTTON", Pin.IN, Pin.PULL_UP)
        except Exception:
            self.user_button = Pin(36, Pin.IN, Pin.PULL_UP)
        self.button_was_down = False
        self.board = board
        self.status_count = 0
        self.battery = None
        if BATTERY_PIN:
            try:
                from machine import ADC
                self.battery = ADC(Pin(BATTERY_PIN))
            except Exception as e:
                print("No battery reading:", e)

    # ---------- upkeep ----------
    def tick(self, mode):
        # Called often in every part of the match: status light + Bluetooth upkeep.
        link = self.link
        connected = link.is_connected()
        if connected and not self.was_connected:
            self.light.identify()  # a laptop just connected: blink so students can see which robot
            link.heard()
            # Tell the new laptop who this robot is - but only once it has sent something:
            # lines sent before the laptop subscribes to the robot's messages are lost.
            self.id_after_rx = True
        if self.id_out and mode == "WAITING" and connected:
            # one info line at a time, between the status lines (only while waiting for a match)
            if time.ticks_diff(time.ticks_ms(), link.last_send) >= SEND_GAP_MS:
                link.send(self.id_out.pop(0))
        if connected and link.silent_ms() > SILENT_LAPTOP_MS:
            print("Laptop went quiet - hanging up so another laptop can connect.")
            link.drop()
            connected = False
        down = self.user_button.value() == 0
        if down and not self.button_was_down:
            print("USER button - hanging up on any laptop and advertising again.")
            link.drop()
            self.light.identify()
            connected = False
        self.button_was_down = down
        if self.was_connected and not connected:
            self.light.field_color = None   # laptop gone: orange again (the next one may not be the field)
        self.was_connected = connected
        link.keep_advertising()
        self.light.update(mode, connected)

    # ---------- robot info (robot.json) ----------
    def id_lines(self):
        # Robot -> laptop, each line 20 bytes or less:
        #   I,b,<board running now>   I,n,<nickname>   I,i,<power input AA|5V|9V>   I,p,<normal power volts>
        #   I,v,<software version, e.g. 0.9.0>
        #   I,r,<board>  (the saved board differs from the running one: restart to use it)
        #   I,e  (end)  or  I,none (no robot.json yet; the laptop offers to set it up)
        p = self.profile
        out = ["I,b," + self.board, "I,v," + VERSION]
        if p is None:
            return out + ["I,none"]
        if p.get("nickname"):
            out.append("I,n," + str(p["nickname"])[:NICK_MAX])
        if p.get("power_input"):
            out.append("I,i," + str(p["power_input"]))
        if p.get("power_normal"):
            try:
                out.append("I,p,%.2f" % float(p["power_normal"]))
            except (TypeError, ValueError):
                pass
        if p.get("board") and p["board"] != self.board:
            out.append("I,r," + p["board"])
        return out + ["I,e"]

    def handle_info(self, line):
        # Laptop -> robot (only while waiting for a match):
        #   I?  send the info again      S,b,V1  S,n,BemoBot2  S,i,5V  S,p,5.30  S,n,  (empty = remove)
        #   S,save   write the changes to robot.json, then send the info again
        if line == "I?":
            self.id_out = self.id_lines()
            return
        parts = line.split(",", 2)
        if len(parts) == 2 and parts[1] == "save":
            if self.id_new:
                p = dict(self.profile or {})
                p.setdefault("board", self.board)   # never save a file without the board
                for k, v in self.id_new.items():
                    if v in ("", None):
                        p.pop(k, None)
                    else:
                        p[k] = v
                try:
                    save_profile(p)
                    self.profile = p
                    self.link.announce(p.get("nickname"))   # used from the next advertising
                    print("robot.json saved:", p)
                except Exception as e:
                    print("Could not save robot.json:", e)
                self.id_new = {}
            self.id_out = self.id_lines()
        elif len(parts) == 3:
            key, value = parts[1], parts[2].strip()
            if key == "b" and value in ("V1", "V2", "XRP"):
                self.id_new["board"] = value
            elif key == "n":
                self.id_new["nickname"] = value[:NICK_MAX]
            elif key == "i" and value in ("AA", "5V", "9V", ""):
                self.id_new["power_input"] = value
            elif key == "p":
                try:
                    self.id_new["power_normal"] = round(float(value), 2) if value else ""
                except ValueError:
                    pass

    def try_servo(self, line):
        # T,<n>,<angle> moves a servo now; T,<n>,off lets it go limp. Only while waiting
        # for a match, so students can find their servo angles before writing them down.
        parts = line.split(",")
        try:
            n = int(parts[1])
            if n not in (1, 2, 3, 4):
                return
            if parts[2] == "off":
                self.bot.servo(n).off()
            else:
                self.bot.servo(n).angle(int(float(parts[2])))
        except (ValueError, IndexError):
            pass

    def try_motor(self, line):
        # M,<3|4>,<-100..100> runs Motor 3/4 now (the web page's Try it buttons, while
        # waiting). The page repeats it while the button is held; if it stops coming for
        # half a second the motor stops by itself.
        parts = line.split(",")
        try:
            n, pct = int(parts[1]), int(float(parts[2]))
            self.bot.motor(n).run(pct)
            self.try_until = time.ticks_add(time.ticks_ms(), 500) if pct else None
        except (ValueError, IndexError):
            pass

    def send_state(self, text):
        # The robot sends with Bluetooth indications, one at a time; a second
        # line sent right after the first is often lost. So after a crash,
        # every other status line is the error report instead, and every third
        # one is the battery report.
        self.status_count += 1
        if self.error and self.err_turn:
            self.link.send("ERR," + self.error)
        elif self.battery and self.status_count % 3 == 0:
            raw = sum(self.battery.read_u16() for _ in range(8)) // 8
            self.link.send("BATT,%d,%s" % (raw, self.board))
        else:
            self.link.send(text)
        self.err_turn = not self.err_turn

    def auto_ms_left(self):
        left = self.auto_secs * 1000 - time.ticks_diff(time.ticks_ms(), self.auto_start)
        return max(0, left)

    # ---------- waiting ----------
    def wait_for_start(self):
        print("TETRIX robot software", VERSION)
        print("Waiting for START from the laptop (SPACE or gamepad START)...")
        self.send_state("STATE,WAITING")
        last_status = time.ticks_ms()
        while True:
            now = time.ticks_ms()
            lines = self.link.read_lines()
            if lines and self.id_after_rx:
                self.id_after_rx = False
                self.id_out = self.id_lines()   # the laptop is listening now
            for line in lines:
                if line == "START":
                    self.error = None
                    self.try_until = None
                    self.bot.stop_all()
                    return
                if line.startswith("AUTO,"):
                    # Autonomous length for the next match, set on the laptop
                    try:
                        self.auto_secs = max(0, min(120, int(line.split(",")[1])))
                    except ValueError:
                        pass
                elif line.startswith("MODE,"):
                    self.pad.set_mode(line)
                elif line.startswith("COLOR,"):
                    self.light.set_field_color(line)
                elif line == "BLINK":
                    self.light.identify()
                elif line.startswith("T,"):
                    self.try_servo(line)          # "Try it" from the web page's Controls window
                elif line.startswith("M,"):
                    self.try_motor(line)
                elif line == "I?" or line.startswith("S,"):
                    self.handle_info(line)        # robot info (robot.json)
                elif line == "BYE":
                    self.link.drop()  # laptop is leaving: hang up so others can see the robot
            if getattr(self, "try_until", None) and time.ticks_diff(now, self.try_until) > 0:
                self.try_until = None
                self.bot.stop_all()               # Try it buttons let go (or the page went quiet)
            self.tick("WAITING")
            if time.ticks_diff(now, last_status) > 1000:
                self.send_state("STATE,WAITING")
                last_status = now
            time.sleep(0.02)

    # ---------- autonomous ----------
    def check_during_auto(self):
        # Called over and over while autonomous runs (from inside every move).
        # Watches for RESET from the laptop and reports the time left.
        for line in self.link.read_lines():
            if line == "RESET":
                self.reset = True
            elif line.startswith("MODE,"):
                self.pad.set_mode(line)
            elif line.startswith("COLOR,"):
                self.light.set_field_color(line)
            elif line == "BLINK":
                self.light.identify()
            elif line == "BYE":
                self.link.drop()  # laptop is leaving; autonomous keeps running
        self.tick("AUTO")
        now = time.ticks_ms()
        if time.ticks_diff(now, self.auto_last_status) > 500:
            self.send_state("STATE,AUTO,%d" % self.auto_ms_left())
            self.auto_last_status = now
        return self.reset

    def run_autonomous(self):
        # Returns False if the match was reset during autonomous.
        bot = self.bot
        secs = self.auto_secs
        if secs <= 0 or self.autonomous is None:
            print("\n--- No autonomous this match: straight to teleop ---")
            return True
        print("\n--- AUTONOMOUS (%d seconds) ---" % secs)
        self.auto_start = time.ticks_ms()
        self.auto_last_status = 0
        self.reset = False
        self.link.send("STATE,AUTO,%d" % (secs * 1000))
        bot.set_deadline(secs)
        bot.abort_check = self.check_during_auto
        try:
            self.autonomous(bot)
        except Exception as e:
            _report_error("autonomous", e)
            self.error = "AUTO"
        bot.stop_all()

        # Wait out the rest of the autonomous period (robot stays still)
        while self.auto_ms_left() > 0 and not self.check_during_auto():
            bot.stop_all()
            time.sleep(0.05)

        bot.abort_check = None
        bot.clear_deadline()
        bot.stop_all()
        self.link.read_lines()  # throw away anything the laptop sent during autonomous
        if self.reset:
            print("Match stopped by the laptop during autonomous.")
            return False
        return True

    # ---------- teleop ----------
    def run_teleop(self):
        # Runs until the laptop sends RESET.
        print("\n--- TELEOP: driving from the laptop ---")
        bot, pad, link = self.bot, self.pad, self.link
        self.send_state("STATE,TELEOP")
        pad.clear()
        last_cmd = time.ticks_add(time.ticks_ms(), -WATCHDOG_MS - 1)   # nothing heard yet
        last_status = time.ticks_ms()
        while True:
            fresh_data = False
            for line in link.read_lines():
                if line[0] == "P":
                    if pad.update(line):
                        fresh_data = True
                elif line.startswith("MODE,"):
                    pad.set_mode(line)
                elif line.startswith("COLOR,"):
                    self.light.set_field_color(line)
                elif line.startswith("DRIVE,"):
                    parts = line.split(",")
                    try:
                        pad.from_drive(_clamp(float(parts[1])), _clamp(float(parts[2])))
                        fresh_data = True
                    except (ValueError, IndexError):
                        pass  # ignore a garbled command
                elif line == "STOP":
                    bot.stop_all()
                elif line == "RESET":
                    print("Match stopped by the laptop.")
                    return
                elif line == "BLINK":
                    self.light.identify()
                elif line == "BYE":
                    bot.stop_all()
                    link.drop()
            if fresh_data:
                last_cmd = time.ticks_ms()

            # Safety watchdog: no laptop or no recent gamepad data -> stop
            alive = link.is_connected() and time.ticks_diff(time.ticks_ms(), last_cmd) <= WATCHDOG_MS
            if not alive:
                bot.stop_all()
                pad.clear()
            elif fresh_data and self.error is None:
                try:
                    self.teleop(bot, pad)
                except Exception as e:
                    _report_error("teleop", e)
                    self.error = "TELEOP"   # teleop stays off until the next match
                    self.err_turn = True
                    bot.stop_all()
                    self.send_state("STATE,TELEOP")
            self.tick("TELEOP")  # status light, and lets the laptop reconnect

            if time.ticks_diff(time.ticks_ms(), last_status) > 1000:
                self.send_state("STATE,TELEOP")
                last_status = time.ticks_ms()

            time.sleep(0.005)

    # ---------- whole program ----------
    def run(self):
        try:
            first_match = True
            while True:
                if self.wait_first or not first_match:
                    self.wait_for_start()
                first_match = False
                if self.run_autonomous():
                    self.run_teleop()
                self.bot.stop_all()
                self.bot.release_servos()   # match over: let the servos go limp
        finally:
            self.bot.stop_all()
            self.bot.release_servos()
            self.light.off()
            print("Program ended - motors stopped.")


def run_match(autonomous, teleop=None, board=None, auto_seconds=20, wait_for_start=True):
    # Start the robot program. Never returns while the robot is on.
    #   autonomous: your autonomous(bot) function (or None for no autonomous)
    #   teleop:     your teleop(bot, pad) function (None = default arcade drive)
    #   board:      leave it out: the robot's own robot.json says which board it has.
    #               ("V1"/"V2" adapter board or "XRP" stock kit here overrides robot.json;
    #               with neither, "V2")
    #   auto_seconds: autonomous length until the laptop sends its own setting
    #   wait_for_start: False = start the match right after power-on (testing only)
    Match(autonomous, teleop, board, auto_seconds, wait_for_start).run()
