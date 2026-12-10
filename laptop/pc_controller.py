"""
TETRIX ROBOT - pc_controller.py  (runs on the LAPTOP with regular Python 3)

Usage:
    python pc_controller.py              -> shows a list of robots to choose from
    python pc_controller.py XRP-220ec    -> connects straight to the robot named XRP-220ec

The robot's name (XRP-xxxxx) is the same one the XRP website shows when you
connect by Bluetooth. tetrix_match.py also prints it when it starts.

Choosing a robot (the "Choose a robot" screen):
    1-9, or arrows + ENTER  -> connect to that robot (gamepad: D-pad + START)
    E                       -> give the highlighted robot a nickname, e.g. "Red 1"
    Only robots that are on AND not already connected to another laptop are listed.
    Nicknames and the last robot used are saved in robots.json next to this file.
    When a laptop connects, the robot blinks its light so you can tell which one it is.

Controls (the window must be selected / in focus):
    SPACE or gamepad START  -> start the match (autonomous, then teleop)
    R or gamepad BACK       -> stop the match; the robot waits for a new START
    S                       -> Settings: autonomous on/off and its length, and the Drive style
                               (1 one stick, 2 two-stick arcade, 3 tank) (between matches;
                               saved in match_settings.json, sent to the robot at START)
    N                       -> disconnect and choose a different robot
    I                       -> blink the robot's light (which robot am I driving?)
    Gamepad                 -> the whole gamepad (sticks, triggers, buttons) goes to
                               the robot ~10 times a second; the robot's teleop(bot, pad)
                               decides what each one does (default: left stick drives,
                               right stick turns)
    Arrow keys              -> drive (always work, gamepad or not): up/down = pad.left_y,
                               left/right = pad.right_x
    G                       -> Gamepad screen: see every stick/button live by its name.
                               Xbox-style gamepads work right away. A gamepad Windows
                               doesn't recognize must be calibrated (C) once and can only
                               drive; the result is saved in gamepad_settings.json.
    ESC or close the window -> stop the robot and quit

Install once:   pip install bleak pygame-ce
(pygame-ce is the maintained version of pygame; the code still says "import pygame")
"""

import asyncio
import json
import os
import math
import sys
import time

import pygame
from bleak import BleakClient, BleakScanner

try:
    import pygame._sdl2.controller as sdl_controller   # standard gamepad names (Xbox layout)
except ImportError:
    sdl_controller = None

# ---------------- SETTINGS ----------------
ROBOT_NAME = sys.argv[1] if len(sys.argv) > 1 else None   # None = show the robot list
SEND_HZ = 30          # Commands per second (also keeps the robot's watchdog happy)
DEADZONE = 0.10       # Ignore small stick wiggles
TRIGGER_DEADZONE = 0.05

# The gamepad message to the robot: P + 6 values (2 hex digits each) + 4 hex digits of
# buttons + newline = 18 bytes, small enough for one Bluetooth packet. The order must
# match AXES and BUTTONS in robot/tetrix_engine.py.
PAD_AXES = ("left_x", "left_y", "right_x", "right_y", "left_trigger", "right_trigger")
PAD_BUTTONS = ("a", "b", "x", "y", "left_bumper", "right_bumper", "back", "start",
               "left_stick", "right_stick", "dpad_up", "dpad_down", "dpad_left", "dpad_right")
KEY_SPEED = 0.6       # Arrow-key drive speed (0-1)
GET_READY_SECONDS = 5 # Autonomous turns red for its last few seconds
PICKUP_SECONDS = 4    # How long "PICK UP CONTROLLERS" flashes when teleop starts

SETTINGS_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "gamepad_settings.json")
ROBOTS_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "robots.json")
MATCH_SETTINGS_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "match_settings.json")
DEFAULT_MATCH_SETTINGS = {"auto_enabled": True, "auto_seconds": 20, "drive_mode": 2}

# Drive styles. The robot's bot.drive_pad(pad) follows the one sent with MODE,<n>.
DRIVE_MODES = {1: "One stick", 2: "Two-stick arcade", 3: "Tank"}
DRIVE_HELP = {1: "Left stick: up/down drives, left/right turns",
              2: "Left stick drives, right stick turns",
              3: "Left stick = left wheels, right stick = right wheels"}


def apply_drive(pad, forward, turn, mode):
    """Put a forward/turn pair (arrow keys, a calibrated non-standard pad) on the
    sticks that this drive mode reads, so it drives the same way in every mode."""
    if mode == 1:
        pad["left_y"], pad["left_x"] = forward, turn
    elif mode == 3:
        pad["left_y"] = max(-1.0, min(1.0, forward + turn))
        pad["right_y"] = max(-1.0, min(1.0, forward - turn))
    else:
        pad["left_y"], pad["right_x"] = forward, turn
AUTO_SECONDS_RANGE = (1, 120)
ROBOT_LIST_SECONDS = 6  # A robot drops off the list if it hasn't been heard for this long

NUS_RX_UUID = "6e400002-b5a3-f393-e0a9-e50e24dcca9e"  # laptop -> robot
NUS_TX_UUID = "6e400003-b5a3-f393-e0a9-e50e24dcca9e"  # robot -> laptop

# Colors
WHITE = (240, 240, 240)
GREY = (150, 150, 155)
BG = (25, 25, 30)
C_OFFLINE = (60, 60, 66)
C_READY = (30, 70, 140)
C_AUTO = (200, 110, 20)
C_AUTO_END = (190, 35, 35)
C_TELEOP = (30, 130, 60)
C_PICKUP = (60, 200, 90)


def clock(seconds):
    seconds = max(0, int(seconds))
    return f"{seconds // 60}:{seconds % 60:02d}"


class App:
    def __init__(self):
        pygame.init()
        pygame.joystick.init()
        if sdl_controller:
            sdl_controller.init()
        self.screen = pygame.display.set_mode((640, 420))
        self.robots = self.load_robots()  # {"names": {"XRP-220ec": "Red 1"}, "last": "XRP-220ec"}
        self.match_settings = self.load_match_settings()
        self.settings_row = 0     # highlighted row on the Settings screen
        self.mode_dirty = True    # drive mode still to be sent to the robot
        self.name = ROBOT_NAME
        self.found = {}           # robots heard on the list screen: name -> (rssi, last seen, device)
        self.sel_name = None      # highlighted robot on the list screen
        self.renaming = None      # nickname being typed, or None
        self.picked_device = None
        self.switch = False       # N pressed: drop this robot and go back to the list
        self.blink_pressed = False
        self.update_caption()
        self.font = pygame.font.SysFont("consolas", 18)
        self.font_small = pygame.font.SysFont("consolas", 14)
        self.font_mid = pygame.font.SysFont("arial", 30, bold=True)
        self.font_big = pygame.font.SysFont("arial", 56, bold=True)
        self.font_huge = pygame.font.SysFont("consolas", 110, bold=True)
        self.font_step = pygame.font.SysFont("arial", 22, bold=True)
        self.all_cal = self.load_settings()
        self.js = None
        self.ctrl = None          # the same gamepad through SDL's standard mapping, if it knows it
        self.ctrl_start = self.ctrl_back = False
        self.cal = None           # this gamepad's saved calibration (None = not set up)
        self.pad = self.empty_pad()  # what goes to the robot: {"left_x": 0.0, ..., "a": False, ...}
        self.robot_error = None   # "AUTO" / "TELEOP" when the robot reports a student-code crash
        if pygame.joystick.get_count() > 0:
            self.set_gamepad(pygame.joystick.Joystick(0))
        self.page = "MATCH" if self.name else "PICK"  # "PICK" (robot list), "MATCH", or "GAMEPAD"
        self.prev_page = self.page
        self.wizard = None        # calibration step number, or None
        self.wiz_note = ""
        self.new_cal = {}
        self.rest = []
        self.status = "Starting..."
        self.connected = False
        self.robot_state = "?"
        self.auto_end = None      # time.monotonic() when autonomous ends
        self.teleop_start = None  # time.monotonic() when teleop began
        self.rx_buffer = ""
        self.quit = False
        self.start_pressed = False
        self.reset_pressed = False

    # ---------- match settings ----------
    @staticmethod
    def load_match_settings():
        settings = dict(DEFAULT_MATCH_SETTINGS)
        try:
            with open(MATCH_SETTINGS_FILE, encoding="utf-8") as f:
                settings.update(json.load(f))
        except (OSError, ValueError):
            pass
        lo, hi = AUTO_SECONDS_RANGE
        settings["auto_seconds"] = max(lo, min(hi, int(settings["auto_seconds"])))
        settings["auto_enabled"] = bool(settings["auto_enabled"])
        if settings.get("drive_mode") not in DRIVE_MODES:
            settings["drive_mode"] = 2
        return settings

    def save_match_settings(self):
        with open(MATCH_SETTINGS_FILE, "w", encoding="utf-8") as f:
            json.dump(self.match_settings, f, indent=2)

    def auto_seconds_to_send(self):
        """Autonomous length for the next match; 0 = no autonomous."""
        s = self.match_settings
        return s["auto_seconds"] if s["auto_enabled"] else 0

    def auto_summary(self):
        s = self.match_settings
        auto = f"Autonomous: {s['auto_seconds']} s" if s["auto_enabled"] else "Autonomous: OFF"
        return f"{auto}   Drive: {DRIVE_MODES[s['drive_mode']]}"

    def match_running(self):
        return self.connected and self.robot_state in ("AUTO", "TELEOP")

    def settings_keys(self, event):
        """Keys on the Settings screen."""
        s = self.match_settings
        lo, hi = AUTO_SECONDS_RANGE
        changed = False
        if event.key in (pygame.K_ESCAPE, pygame.K_s):
            self.page = "MATCH"
        elif event.key in (pygame.K_UP, pygame.K_DOWN):
            self.settings_row = (self.settings_row + (1 if event.key == pygame.K_DOWN else -1)) % 3
        elif self.settings_row == 2 and event.key in (pygame.K_LEFT, pygame.K_RIGHT,
                                                       pygame.K_SPACE, pygame.K_RETURN):
            step = -1 if event.key == pygame.K_LEFT else 1
            s["drive_mode"] = (s["drive_mode"] - 1 + step) % 3 + 1
            self.mode_dirty = True        # sent to the robot right away
            changed = True
        elif self.settings_row == 0 and event.key in (pygame.K_LEFT, pygame.K_RIGHT,
                                                       pygame.K_SPACE, pygame.K_RETURN):
            s["auto_enabled"] = not s["auto_enabled"]
            changed = True
        elif self.settings_row == 1 and event.key in (pygame.K_LEFT, pygame.K_RIGHT):
            step = 5 if event.mod & pygame.KMOD_SHIFT else 1
            step = step if event.key == pygame.K_RIGHT else -step
            s["auto_seconds"] = max(lo, min(hi, s["auto_seconds"] + step))
            changed = True
        if changed:
            self.save_match_settings()

    # ---------- robot list ----------
    @staticmethod
    def load_robots():
        try:
            with open(ROBOTS_FILE, encoding="utf-8") as f:
                data = json.load(f)
        except (OSError, ValueError):
            data = {}
        data.setdefault("names", {})
        data.setdefault("last", None)
        return data

    def save_robots(self):
        with open(ROBOTS_FILE, "w", encoding="utf-8") as f:
            json.dump(self.robots, f, indent=2)

    def label(self, name):
        """'Red 1 (XRP-220ec)' if the robot has a nickname, else just its name."""
        nick = self.robots["names"].get(name)
        return f"{nick} ({name})" if nick else name

    def update_caption(self):
        pygame.display.set_caption(f"TETRIX Driver - {self.label(self.name) if self.name else 'choose a robot'}")

    def visible_robots(self):
        now = time.monotonic()
        names = [n for n, (_r, seen, _d) in self.found.items() if now - seen < ROBOT_LIST_SECONDS]
        return sorted(names, key=lambda n: (self.robots["names"].get(n, "~"), n))

    def move_selection(self, step):
        robots = self.visible_robots()
        if not robots:
            return
        i = robots.index(self.sel_name) if self.sel_name in robots else -step
        self.sel_name = robots[max(0, min(len(robots) - 1, i + step))]

    def choose(self, name):
        if name not in self.found:
            return
        self.name = name
        self.picked_device = self.found[name][2]
        self.robots["last"] = name
        self.save_robots()
        self.update_caption()
        self.page = "MATCH"

    def pick_keys(self, event):
        """Keys on the robot list screen."""
        if self.renaming is not None:
            if event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                nick = self.renaming.strip()
                if nick:
                    self.robots["names"][self.sel_name] = nick
                else:
                    self.robots["names"].pop(self.sel_name, None)
                self.save_robots()
                self.renaming = None
            elif event.key == pygame.K_ESCAPE:
                self.renaming = None
            elif event.key == pygame.K_BACKSPACE:
                self.renaming = self.renaming[:-1]
            return
        robots = self.visible_robots()
        if event.key == pygame.K_ESCAPE:
            self.quit = True
        elif event.key == pygame.K_UP:
            self.move_selection(-1)
        elif event.key == pygame.K_DOWN:
            self.move_selection(1)
        elif event.key in (pygame.K_RETURN, pygame.K_KP_ENTER) and self.sel_name in robots:
            self.choose(self.sel_name)
        elif pygame.K_1 <= event.key <= pygame.K_9 and event.key - pygame.K_1 < len(robots):
            self.choose(robots[event.key - pygame.K_1])
        elif event.key == pygame.K_e and self.sel_name in robots:
            self.renaming = self.robots["names"].get(self.sel_name, "")
        elif event.key == pygame.K_g:
            self.prev_page, self.page = "PICK", "GAMEPAD"

    # ---------- gamepad setup ----------
    @staticmethod
    def load_settings():
        try:
            with open(SETTINGS_FILE, encoding="utf-8") as f:
                return json.load(f)
        except (OSError, ValueError):
            return {}

    def save_settings(self):
        with open(SETTINGS_FILE, "w", encoding="utf-8") as f:
            json.dump(self.all_cal, f, indent=2)

    @staticmethod
    def pad_key(js):
        # The same controller can show up with a different layout depending on how
        # it is connected (an Xbox One pad: 8 axes over one connection, 6 over another),
        # so each layout gets its own calibration.
        return f"{js.get_name()} ({js.get_numaxes()} axes, {js.get_numbuttons()} buttons)"

    def set_gamepad(self, js, index=0):
        self.js = js
        self.ctrl = None
        if js and sdl_controller:
            try:
                if sdl_controller.is_controller(index):
                    self.ctrl = sdl_controller.Controller(index)
            except Exception as e:
                print("Standard gamepad mapping not available:", e)
        self.cal = self.all_cal.get(self.pad_key(js)) if js else None
        if js:
            if self.ctrl:
                how = " - standard gamepad, ready"
            elif self.cal:
                how = " - not a standard gamepad: calibrated stick drives, buttons not sent"
            else:
                how = " - NOT a standard gamepad and NOT CALIBRATED: press G, then C"
            print(f"Gamepad: {js.get_name()} ({js.get_numaxes()} axes, {js.get_numbuttons()} buttons)" + how)

    # ---------- the gamepad message ----------
    @staticmethod
    def empty_pad():
        pad = {name: 0.0 for name in PAD_AXES}
        pad.update({name: False for name in PAD_BUTTONS})
        return pad

    def read_standard_pad(self):
        """Every stick, trigger and button of a standard gamepad, by name."""
        c = self.ctrl
        stick = lambda axis, sign=1: sign * max(-1.0, c.get_axis(axis) / 32767)
        trig = lambda axis: max(0.0, c.get_axis(axis) / 32767)
        pad = {
            "left_x": stick(pygame.CONTROLLER_AXIS_LEFTX),
            "left_y": stick(pygame.CONTROLLER_AXIS_LEFTY, -1),   # + = pushed forward
            "right_x": stick(pygame.CONTROLLER_AXIS_RIGHTX),
            "right_y": stick(pygame.CONTROLLER_AXIS_RIGHTY, -1),
            "left_trigger": trig(pygame.CONTROLLER_AXIS_TRIGGERLEFT),
            "right_trigger": trig(pygame.CONTROLLER_AXIS_TRIGGERRIGHT),
        }
        for name in PAD_AXES:
            dz = TRIGGER_DEADZONE if name.endswith("trigger") else DEADZONE
            if abs(pad[name]) < dz:
                pad[name] = 0.0
        buttons = {
            "a": pygame.CONTROLLER_BUTTON_A, "b": pygame.CONTROLLER_BUTTON_B,
            "x": pygame.CONTROLLER_BUTTON_X, "y": pygame.CONTROLLER_BUTTON_Y,
            "left_bumper": pygame.CONTROLLER_BUTTON_LEFTSHOULDER,
            "right_bumper": pygame.CONTROLLER_BUTTON_RIGHTSHOULDER,
            "back": pygame.CONTROLLER_BUTTON_BACK, "start": pygame.CONTROLLER_BUTTON_START,
            "left_stick": pygame.CONTROLLER_BUTTON_LEFTSTICK,
            "right_stick": pygame.CONTROLLER_BUTTON_RIGHTSTICK,
            "dpad_up": pygame.CONTROLLER_BUTTON_DPAD_UP, "dpad_down": pygame.CONTROLLER_BUTTON_DPAD_DOWN,
            "dpad_left": pygame.CONTROLLER_BUTTON_DPAD_LEFT, "dpad_right": pygame.CONTROLLER_BUTTON_DPAD_RIGHT,
        }
        for name, b in buttons.items():
            pad[name] = bool(c.get_button(b))
        return pad

    @staticmethod
    def pad_line(pad):
        """The 18-byte message for the robot: 'P' + 6 values + 4 button digits + newline."""
        out = "P"
        for name in PAD_AXES:
            n = int(round(max(-1.0, min(1.0, pad[name])) * 100))
            out += f"{n & 0xFF:02X}"
        bits = sum(1 << i for i, name in enumerate(PAD_BUTTONS) if pad[name])
        return out + f"{bits:04X}\n"

    def pad_summary(self):
        p = self.pad
        held = " ".join(n.upper() for n in PAD_BUTTONS if p[n])
        return (f"LX{p['left_x']:+.1f} LY{p['left_y']:+.1f} RX{p['right_x']:+.1f} RY{p['right_y']:+.1f}"
                f" LT{p['left_trigger']:.1f} RT{p['right_trigger']:.1f} {held}")

    def axes(self):
        return [self.js.get_axis(a) for a in range(self.js.get_numaxes())] if self.js else []

    WIZARD_STEPS = [
        "Let go of the gamepad completely. Then press SPACE.",
        "Push the LEFT stick fully FORWARD and hold. Press SPACE.",
        "Push the LEFT stick fully RIGHT and hold. Press SPACE.",
        "Press the gamepad button that should START the match.",
        "Press the gamepad button that should STOP the match.",
    ]

    def wizard_space(self):
        """SPACE pressed during calibration: record the stick for this step."""
        if self.wizard == 0:
            self.rest = self.axes()
            self.new_cal = {}
            self.wizard, self.wiz_note = 1, ""
        elif self.wizard in (1, 2):
            moved = [v - r for v, r in zip(self.axes(), self.rest)]
            if self.wizard == 2:
                moved[self.new_cal["speed_axis"]] = 0  # must be a different axis
            best = max(range(len(moved)), key=lambda a: abs(moved[a]), default=None)
            if best is None or abs(moved[best]) < 0.5:
                self.wiz_note = "No stick movement seen - push it all the way and try again."
                return
            key = "speed" if self.wizard == 1 else "turn"
            self.new_cal[key + "_axis"] = best
            self.new_cal[key + "_sign"] = 1 if moved[best] > 0 else -1
            self.wizard, self.wiz_note = self.wizard + 1, ""

    def wizard_button(self, button):
        """Gamepad button pressed during calibration."""
        if self.wizard == 3:
            self.new_cal["start_button"] = button
            self.wizard, self.wiz_note = 4, ""
        elif self.wizard == 4:
            if button == self.new_cal["start_button"]:
                self.wiz_note = "That is the START button - pick a different one."
                return
            self.new_cal["reset_button"] = button
            drift = max(abs(self.rest[self.new_cal["turn_axis"]]), abs(self.rest[self.new_cal["speed_axis"]]))
            self.new_cal["deadzone"] = round(max(DEADZONE, drift + 0.05), 2)
            self.all_cal[self.pad_key(self.js)] = self.new_cal
            self.save_settings()
            self.cal = self.new_cal
            self.wizard, self.wiz_note = None, "Saved! This gamepad can drive now."
            print("Gamepad calibration saved:", self.cal)

    # ---------- input ----------
    def poll(self):
        """Handle window events and read the gamepad/keyboard."""
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                self.quit = True
            elif event.type == pygame.TEXTINPUT:
                if self.page == "PICK" and self.renaming is not None:
                    self.renaming = (self.renaming + event.text)[:16]
            elif event.type == pygame.KEYDOWN and self.page == "PICK":
                self.pick_keys(event)
            elif event.type == pygame.KEYDOWN and self.page == "SETTINGS":
                self.settings_keys(event)
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    if self.page == "GAMEPAD":
                        self.page, self.wizard = self.prev_page, None
                    else:
                        self.quit = True
                elif event.key == pygame.K_g:
                    if self.page == "GAMEPAD":
                        self.page = self.prev_page
                    else:
                        self.prev_page, self.page = self.page, "GAMEPAD"
                    self.wizard, self.wiz_note = None, ""
                elif event.key == pygame.K_n and self.page == "MATCH":
                    self.switch = True
                elif event.key == pygame.K_i and self.page == "MATCH":
                    self.blink_pressed = True
                elif event.key == pygame.K_s and self.page == "MATCH" and not self.match_running():
                    self.page = "SETTINGS"  # only between matches, so the robot is never left running
                elif self.page == "GAMEPAD":
                    if event.key == pygame.K_c:
                        if self.js:
                            self.wizard, self.wiz_note = 0, ""
                        else:
                            self.wiz_note = "Plug in a gamepad first."
                    elif event.key == pygame.K_SPACE and self.wizard is not None:
                        self.wizard_space()
                elif event.key == pygame.K_SPACE:
                    self.start_pressed = True
                elif event.key == pygame.K_r:
                    self.reset_pressed = True
            elif event.type == pygame.JOYHATMOTION and self.page == "PICK" and self.renaming is None:
                if event.value[1]:
                    self.move_selection(-event.value[1])  # D-pad up = move up the list
            elif event.type == pygame.JOYBUTTONDOWN:
                if self.page == "GAMEPAD":
                    if self.wizard in (3, 4):
                        self.wizard_button(event.button)
                elif self.ctrl:
                    pass  # standard gamepad: START/BACK are read by name below
                elif self.page == "PICK":
                    if self.cal and event.button == self.cal["start_button"] and self.renaming is None:
                        self.choose(self.sel_name)
                elif self.cal and self.page == "MATCH":
                    if event.button == self.cal["start_button"]:
                        self.start_pressed = True
                    elif event.button == self.cal["reset_button"]:
                        self.reset_pressed = True
            elif event.type == pygame.JOYDEVICEADDED and self.js is None:
                self.set_gamepad(pygame.joystick.Joystick(event.device_index), event.device_index)
            elif event.type == pygame.JOYDEVICEREMOVED and self.js is not None:
                if event.instance_id == self.js.get_instance_id():
                    print("Gamepad unplugged")
                    self.set_gamepad(None)
                    self.wizard = None

        # Standard gamepad: START and BACK start/stop the match (and START picks a robot)
        if self.ctrl:
            start = bool(self.ctrl.get_button(pygame.CONTROLLER_BUTTON_START))
            back = bool(self.ctrl.get_button(pygame.CONTROLLER_BUTTON_BACK))
            if start and not self.ctrl_start:
                if self.page == "MATCH":
                    self.start_pressed = True
                elif self.page == "PICK" and self.renaming is None:
                    self.choose(self.sel_name)
            if back and not self.ctrl_back and self.page == "MATCH":
                self.reset_pressed = True
            self.ctrl_start, self.ctrl_back = start, back

        pad = self.empty_pad()
        if self.page == "MATCH":   # the robot never moves unless the match screen is showing
            if self.ctrl:
                pad = self.read_standard_pad()
            elif self.js and self.cal and max(self.cal["turn_axis"], self.cal["speed_axis"]) < self.js.get_numaxes():
                # Not a standard gamepad: its calibrated stick drives (forward -> left_y,
                # turn -> right_x, what the default arcade drive reads); no buttons.
                dz = self.cal.get("deadzone", DEADZONE)
                turn = self.cal["turn_sign"] * self.js.get_axis(self.cal["turn_axis"])
                speed = self.cal["speed_sign"] * self.js.get_axis(self.cal["speed_axis"])
                turn = 0.0 if abs(turn) < dz else max(-1.0, min(1.0, turn))
                speed = 0.0 if abs(speed) < dz else max(-1.0, min(1.0, speed))
                apply_drive(pad, speed, turn, self.match_settings["drive_mode"])
            keys = pygame.key.get_pressed()
            if keys[pygame.K_UP] or keys[pygame.K_DOWN] or keys[pygame.K_LEFT] or keys[pygame.K_RIGHT]:
                fwd = KEY_SPEED if keys[pygame.K_UP] else (-KEY_SPEED if keys[pygame.K_DOWN] else 0.0)
                turn = KEY_SPEED if keys[pygame.K_RIGHT] else (-KEY_SPEED if keys[pygame.K_LEFT] else 0.0)
                apply_drive(pad, fwd, turn, self.match_settings["drive_mode"])
        self.pad = pad

    # ---------- screen ----------
    def center(self, font, text, y, color=WHITE):
        surf = font.render(text, True, color)
        self.screen.blit(surf, surf.get_rect(center=(self.screen.get_width() // 2, y)))

    def banner(self):
        """The big colored box that shows what the match is doing."""
        now = time.monotonic()
        box = pygame.Rect(12, 12, self.screen.get_width() - 24, 250)

        if not self.connected:
            pygame.draw.rect(self.screen, C_OFFLINE, box, border_radius=12)
            self.center(self.font_big, "NOT CONNECTED", 90)
            self.center(self.font_step, f"Looking for {self.label(self.name) if self.name else 'the robot'}...", 160, GREY)
            self.center(self.font_step, "Press N to pick a different robot", 200, GREY)
            return

        if self.robot_state == "AUTO":
            left = (self.auto_end - now) if self.auto_end else 0
            ending = left <= GET_READY_SECONDS
            pygame.draw.rect(self.screen, C_AUTO_END if ending else C_AUTO, box, border_radius=12)
            self.center(self.font_mid, "AUTONOMOUS", 45)
            self.center(self.font_huge, clock(math.ceil(left)), 135)
            self.center(self.font_mid, "GET READY TO DRIVE!" if ending else "Hands off the controllers", 225)
            return

        if self.robot_state == "TELEOP":
            elapsed = now - self.teleop_start if self.teleop_start else 99
            if elapsed < PICKUP_SECONDS:
                flash = int(elapsed * 4) % 2 == 0
                pygame.draw.rect(self.screen, C_PICKUP if flash else WHITE, box, border_radius=12)
                ink = WHITE if flash else C_TELEOP
                self.center(self.font_big, "PICK UP", 90, ink)
                self.center(self.font_big, "CONTROLLERS!", 160, ink)
                self.center(self.font_mid, "Driver control - GO!", 225, ink)
            else:
                pygame.draw.rect(self.screen, C_TELEOP, box, border_radius=12)
                self.center(self.font_mid, "DRIVER CONTROL", 45)
                self.center(self.font_huge, clock(elapsed), 135)
                self.center(self.font_mid, "Press R to stop the match", 225)
            return

        # WAITING (or not reported yet)
        pygame.draw.rect(self.screen, C_READY, box, border_radius=12)
        self.center(self.font_big, "READY", 75)
        self.center(self.font_mid, "Press SPACE / START to begin", 140)
        self.center(self.font_step, f"{self.auto_summary()}   (S = settings)", 190)
        self.center(self.font, "I = blink the robot's light", 230, (190, 200, 230))

    def draw(self):
        self.screen.fill(BG)
        if self.page in ("GAMEPAD", "PICK", "SETTINGS"):
            {"GAMEPAD": self.draw_gamepad, "PICK": self.draw_pick, "SETTINGS": self.draw_settings}[self.page]()
            pygame.display.flip()
            return
        self.banner()
        if not self.js:
            pad = "Keyboard (arrow keys)"
        elif self.ctrl:
            pad = self.js.get_name()
        elif self.cal:
            pad = f"{self.js.get_name()} (stick only)"
        else:
            pad = f"{self.js.get_name()} - NOT SET UP, press G"
        warn = self.js and not self.ctrl and not self.cal
        error = self.robot_error and self.connected
        lines = [
            f"Robot: {self.label(self.name) if self.name else '-'}   {self.status}"[:62],
            f"Input: {pad}"[:62],
            f"ROBOT CODE ERROR in {self.robot_error.lower()} - see XRP website" if error
            else self.pad_summary()[:62],
            "SPACE begin  R stop  S settings  N robot  G pad  ESC quit",
        ]
        for i, text in enumerate(lines):
            color = GREY if i == 3 else WHITE
            if i == 1 and warn:
                color = (255, 200, 60)
            if i == 2 and error:
                color = (255, 110, 110)
            self.screen.blit(self.font.render(text, True, color), (16, 280 + i * 32))
        pygame.display.flip()

    def draw_settings(self):
        """Settings screen: autonomous on/off and its length, drive style."""
        text = lambda s, x, y, c=WHITE, f=None: self.screen.blit((f or self.font).render(s, True, c), (x, y))
        self.center(self.font_mid, "MATCH SETTINGS", 30)
        self.center(self.font, "Saved on this laptop and sent to the robot.", 60, GREY)
        s = self.match_settings
        rows = [
            ("Autonomous", "ON" if s["auto_enabled"] else "OFF", True),
            ("Autonomous length", f"{s['auto_seconds']} seconds", s["auto_enabled"]),
            ("Drive", f"{s['drive_mode']}  {DRIVE_MODES[s['drive_mode']]}", True),
        ]
        for i, (label, value, active) in enumerate(rows):
            y = 88 + i * 58
            row = pygame.Rect(16, y, self.screen.get_width() - 32, 48)
            pygame.draw.rect(self.screen, C_READY if i == self.settings_row else C_OFFLINE, row, border_radius=8)
            ink = WHITE if active else GREY
            text(label, 32, y + 11, ink, self.font_step)
            text(f"<  {value}  >", 300, y + 11, ink, self.font_step)
        text(DRIVE_HELP[s["drive_mode"]], 32, 268, (190, 200, 230))
        if not s["auto_enabled"]:
            text("With autonomous OFF, START goes straight to driver control.", 32, 294, (255, 200, 60))
        text("Up/Down = choose    Left/Right = change    Shift = 5 s steps", 16, 336)
        text("S or ESC = back", 16, 366, GREY)

    def draw_pick(self):
        """Robot list: every XRP that is on and not already taken by another laptop."""
        text = lambda s, x, y, c=WHITE, f=None: self.screen.blit((f or self.font).render(s, True, c), (x, y))
        self.center(self.font_mid, "CHOOSE A ROBOT", 32)
        self.center(self.font, "Robots already connected to another laptop are not listed.", 66, GREY)

        robots = self.visible_robots()
        if self.sel_name not in robots and robots:
            last = self.robots["last"]
            self.sel_name = last if last in robots else robots[0]
        if not robots:
            dots = "." * (int(time.monotonic() * 2) % 4)
            self.center(self.font_step, f"Searching for robots{dots}", 150)
            self.center(self.font, "Make sure each robot is switched on.", 190, GREY)
        for i, name in enumerate(robots[:7]):
            y = 92 + i * 36
            row = pygame.Rect(16, y, self.screen.get_width() - 32, 32)
            selected = name == self.sel_name
            pygame.draw.rect(self.screen, C_READY if selected else C_OFFLINE, row, border_radius=6)
            nick = self.robots["names"].get(name, "")
            if selected and self.renaming is not None:
                cursor = "_" if int(time.monotonic() * 2) % 2 == 0 else " "
                nick = self.renaming + cursor
            text(f"{i + 1}", 28, y + 6, (255, 200, 60), self.font_step)
            text(nick or "(no nickname)", 60, y + 4, WHITE if nick else GREY, self.font_step)
            text(name, 330, y + 7)
            if name == self.robots["last"]:
                text("last used", 450, y + 7, GREY)
            # Signal strength bars
            rssi = self.found[name][0] or -100
            bars = 4 if rssi > -60 else 3 if rssi > -70 else 2 if rssi > -80 else 1
            for b in range(4):
                h = 6 + b * 5
                color = C_PICKUP if b < bars else (90, 90, 96)
                pygame.draw.rect(self.screen, color, (560 + b * 9, y + 26 - h, 6, h))

        if self.renaming is not None:
            text(f"Type a nickname for {self.sel_name}.  ENTER = save   ESC = cancel", 16, 352, (255, 200, 60))
            text("Leave it empty and press ENTER to remove the nickname.", 16, 380, GREY)
        else:
            text("1-9, or arrows + ENTER = connect      E = nickname", 16, 352)
            text("Gamepad: D-pad + START     G = gamepad setup     ESC = quit", 16, 380, GREY)

    def draw_gamepad(self):
        """Gamepad screen: every axis and button live, plus the calibration steps."""
        text = lambda s, x, y, c=WHITE, f=None: self.screen.blit((f or self.font).render(s, True, c), (x, y))
        text("GAMEPAD TEST", 16, 10, WHITE, self.font_step)
        if not self.js:
            text("No gamepad found - plug one in.", 16, 60)
        elif self.ctrl and self.wizard is None:
            text(self.js.get_name()[:34], 220, 14, GREY)
            self.draw_standard_pad()
            text("Standard gamepad: no calibration needed.", 16, 300, C_PICKUP)
            text("These names are what the robot's teleop(bot, pad) sees.", 16, 324, GREY)
            text("START = start match, BACK = stop match.", 16, 348, GREY)
            back = "robot list" if self.prev_page == "PICK" else "match"
            text(f"Robot stays still here.  G or ESC = back to {back}", 16, 380, GREY)
            return
        else:
            text(self.js.get_name()[:34], 220, 14, GREY)
            cal = self.wizard is None and self.cal or self.new_cal

            # Axes: a bar per axis, centered at 0
            for a, v in enumerate(self.axes()[:8]):
                y = 50 + a * 27
                tag = ""
                if cal.get("speed_axis") == a:
                    tag = "SPEED" + (" rev" if cal.get("speed_sign") == -1 else "")
                elif cal.get("turn_axis") == a:
                    tag = "TURN" + (" rev" if cal.get("turn_sign") == -1 else "")
                text(f"Axis {a}", 16, y)
                bar = pygame.Rect(92, y + 2, 180, 16)
                pygame.draw.rect(self.screen, C_OFFLINE, bar)
                mid = bar.centerx
                w = int(v * bar.width / 2)
                fill = pygame.Rect(min(mid, mid + w), bar.y, abs(w), bar.height)
                pygame.draw.rect(self.screen, C_PICKUP if tag else C_READY, fill)
                pygame.draw.line(self.screen, WHITE, (mid, bar.y - 2), (mid, bar.bottom + 2))
                text(f"{v:+.2f}", 280, y)
                text(tag, 346, y, C_PICKUP)

            # Buttons: lit while held
            for b in range(min(self.js.get_numbuttons(), 20)):
                x = 430 + (b % 4) * 50
                y = 50 + (b // 4) * 40
                held = self.js.get_button(b)
                box = pygame.Rect(x, y, 44, 32)
                pygame.draw.rect(self.screen, C_AUTO if held else C_OFFLINE, box, border_radius=6)
                label = str(b)
                if cal.get("start_button") == b:
                    label += " ST"
                elif cal.get("reset_button") == b:
                    label += " SP"
                s = self.font.render(label, True, WHITE)
                self.screen.blit(s, s.get_rect(center=box.center))
            for h in range(self.js.get_numhats()):
                text(f"D-pad {h}: {self.js.get_hat(h)}", 430, 260 + h * 22, GREY)

        # Bottom: calibration steps or help
        y = 285
        if self.wizard is not None:
            text(f"Calibrate - step {self.wizard + 1} of {len(self.WIZARD_STEPS)}", 16, y, GREY)
            text(self.WIZARD_STEPS[self.wizard], 16, y + 26, (255, 200, 60), self.font_step)
        elif self.cal:
            text("Calibrated. Green bars = what drives. ST = start, SP = stop.", 16, y, GREY)
        elif self.js:
            text("This gamepad is NOT set up - it can't drive yet.", 16, y, (255, 200, 60), self.font_step)
        if self.wiz_note:
            text(self.wiz_note, 16, y + 60, C_PICKUP if self.wiz_note.startswith("Saved") else (255, 120, 120))
        text("The robot stays still on this screen.", 16, y + 90, GREY)
        back = "robot list" if self.prev_page == "PICK" else "match"
        text(f"C = calibrate    G or ESC = back to {back}", 16, y + 112, GREY)

    def draw_standard_pad(self):
        """Live view of a standard gamepad by the names students use (pad.left_y, pad.a, ...)."""
        text = lambda s, x, y, c=WHITE: self.screen.blit(self.font.render(s, True, c), (x, y))
        pad = self.read_standard_pad()
        for i, name in enumerate(PAD_AXES):
            y = 50 + i * 30
            v = pad[name]
            text(name, 16, y)
            bar = pygame.Rect(170, y + 2, 150, 16)
            pygame.draw.rect(self.screen, C_OFFLINE, bar)
            if name.endswith("trigger"):
                pygame.draw.rect(self.screen, C_PICKUP, (bar.x, bar.y, int(v * bar.width), bar.height))
            else:
                mid, w = bar.centerx, int(v * bar.width / 2)
                pygame.draw.rect(self.screen, C_PICKUP, (min(mid, mid + w), bar.y, abs(w), bar.height))
                pygame.draw.line(self.screen, WHITE, (mid, bar.y - 2), (mid, bar.bottom + 2))
            text(f"{v:+.2f}", 330, y)
        for i, name in enumerate(PAD_BUTTONS):
            x = 400 + (i % 2) * 118
            y = 46 + (i // 2) * 33
            box = pygame.Rect(x, y, 112, 28)
            pygame.draw.rect(self.screen, C_AUTO if pad[name] else C_OFFLINE, box, border_radius=6)
            s = self.font_small.render(name, True, WHITE)
            self.screen.blit(s, s.get_rect(center=box.center))

    async def wait(self, task):
        """Keep the window alive while a Bluetooth task runs."""
        while not task.done():
            self.poll()
            self.draw()
            if self.quit or self.switch:
                task.cancel()
                break
            await asyncio.sleep(1 / SEND_HZ)
        return task.result() if task.done() and not task.cancelled() else None

    # ---------- messages from the robot ----------
    def on_notify(self, _sender, data: bytearray):
        self.rx_buffer += data.decode(errors="ignore")
        *lines, self.rx_buffer = self.rx_buffer.split("\n")
        for line in lines:
            line = line.strip()
            if line.startswith("STATE,"):
                self.set_state(line.split(",")[1:])
            elif line.startswith("ERR,"):
                self.robot_error = line.split(",")[1]   # student code crashed on the robot

    def set_state(self, parts):
        state = parts[0]
        now = time.monotonic()
        if state == "AUTO":
            ms_left = None
            if len(parts) > 1:
                try:
                    ms_left = int(parts[1])
                except ValueError:
                    pass
            if ms_left is not None:
                new_end = now + ms_left / 1000
                # Follow the robot's clock, but ignore small Bluetooth delays
                if self.auto_end is None or self.robot_state != "AUTO" or abs(new_end - self.auto_end) > 0.3:
                    self.auto_end = new_end
            elif self.robot_state != "AUTO":
                self.auto_end = now + 20
        elif state == "TELEOP" and self.robot_state != "TELEOP":
            self.teleop_start = now
        self.robot_state = state

    async def pick_robot(self):
        """Show the robot list (scanning the whole time) until one is chosen."""
        self.connected = False
        self.found = {}

        def heard(device, adv):
            name = adv.local_name or device.name or ""
            if name.startswith("XRP-"):
                self.found[name] = (adv.rssi, time.monotonic(), device)

        scanner = BleakScanner(detection_callback=heard)
        try:
            # Start through self.wait() so the window keeps handling Windows
            # messages - Bluetooth on Windows needs that to work.
            await self.wait(asyncio.ensure_future(scanner.start()))
        except Exception as e:
            print("Bluetooth error:", e)
            self.status = f"Bluetooth error (is Bluetooth on?): {e}"[:60]
            await asyncio.sleep(2)
            return
        try:
            while not self.quit and self.in_picker():
                self.poll()
                self.draw()
                await asyncio.sleep(1 / SEND_HZ)
        finally:
            try:
                await self.wait(asyncio.ensure_future(scanner.stop()))
            except Exception:
                pass

    def in_picker(self):
        """True while the robot list is showing (or the Gamepad screen opened from it)."""
        return self.page == "PICK" or (self.page == "GAMEPAD" and self.prev_page == "PICK")

    # ---------- main loop ----------
    async def run(self):
        while not self.quit:
            # 0. Choose a robot from the list (at startup, or after N)
            if self.switch or not self.name:
                self.switch = False
                self.name = None
                self.page = "PICK"
                self.update_caption()
            if self.in_picker():
                await self.pick_robot()
                continue

            # 1. Find the robot
            self.connected = False
            self.status = "Searching..."
            self.robot_state = "?"
            device, self.picked_device = self.picked_device, None
            if device is None:
                try:
                    device = await self.wait(asyncio.ensure_future(
                        BleakScanner.find_device_by_name(self.name, timeout=5.0)))
                except Exception as e:
                    self.status = f"Bluetooth error (is it on?): {e}"[:60]
                    await self.wait(asyncio.ensure_future(asyncio.sleep(2)))
                    continue
            if self.quit:
                break
            if self.switch:
                continue
            if device is None:
                self.status = "Not found - is it on? Retrying..."
                continue

            # 2. Connect
            self.status = "Connecting..."
            client = BleakClient(device)
            try:
                await self.wait(asyncio.ensure_future(client.connect(timeout=10.0)))
                if self.quit or self.switch or not client.is_connected:
                    continue
                self.rx_buffer = ""
                await client.start_notify(NUS_TX_UUID, self.on_notify)
                self.status = "CONNECTED"
                self.connected = True
                self.robot_error = None
                self.start_pressed = False
                self.reset_pressed = False
                self.blink_pressed = False
                self.mode_dirty = True    # tell this robot the drive style

                # 3. Drive loop
                while client.is_connected and not self.quit and not self.switch:
                    self.poll()
                    if self.mode_dirty:
                        await client.write_gatt_char(NUS_RX_UUID, f"MODE,{self.match_settings['drive_mode']}\n".encode(),
                                                     response=True)
                        self.mode_dirty = False
                    if self.blink_pressed:
                        await client.write_gatt_char(NUS_RX_UUID, b"BLINK\n", response=True)
                        self.blink_pressed = False
                    if self.reset_pressed:
                        await client.write_gatt_char(NUS_RX_UUID, b"RESET\n", response=True)
                        self.reset_pressed = False
                        self.start_pressed = False
                    elif self.start_pressed:
                        # Drive style (kept separate: every write stays within 20 bytes), then this
                        # match's autonomous length (0 = none), then start
                        await client.write_gatt_char(NUS_RX_UUID, f"MODE,{self.match_settings['drive_mode']}\n".encode(),
                                                     response=True)
                        cmd = f"AUTO,{self.auto_seconds_to_send()}\nSTART\n"
                        await client.write_gatt_char(NUS_RX_UUID, cmd.encode(), response=True)
                        self.start_pressed = False
                        self.robot_error = None
                    # The whole gamepad, as often as Bluetooth allows (~9 a second on Windows) (also keeps the robot's watchdog happy).
                    # The XRP's link only accepts acknowledged writes (response=True)
                    await client.write_gatt_char(NUS_RX_UUID, self.pad_line(self.pad).encode(), response=True)
                    self.draw()
                    await asyncio.sleep(1 / SEND_HZ)

                if not self.quit and not self.switch:
                    self.status = "Connection lost - reconnecting..."
            except Exception as e:
                self.status = f"Error: {e}"[:60]
                await asyncio.sleep(1)
            finally:
                self.connected = False
                # Always try to stop the robot before letting go of the link
                if client.is_connected:
                    try:
                        # STOP the motors, then BYE: the robot hangs up itself, because
                        # Windows sometimes leaves the link half-open after we let go,
                        # which would hide the robot from the other laptops.
                        await client.write_gatt_char(NUS_RX_UUID, b"STOP\nBYE\n", response=True)
                    except Exception:
                        pass
                    try:
                        await client.disconnect()
                    except Exception:
                        pass

        pygame.quit()


if __name__ == "__main__":
    try:
        asyncio.run(App().run())
    except KeyboardInterrupt:
        pass
    print("Driver station closed.")
