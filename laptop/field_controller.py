"""
TETRIX ROBOT - field_controller.py  (the FIELD program: one laptop, up to 3 robots)

    python field_controller.py

One laptop runs a match for up to 3 robots, each driven by its own gamepad, and starts
them all at the same moment. For practice with one robot, keep using pc_controller.py.

Setup screen
    1-9            that robot (from the list): first press = first free spot (Red, Blue,
                   Green); each press after = the next free spot; no free spot after it =
                   off the field. Its light switches color at once. Spots are fixed: taking
                   a robot off leaves its spot empty, nobody else moves.
    Gamepad START  claim a robot: the gamepad takes the first robot that has no gamepad
                   yet, and that robot blinks. Press START again to move to the next free robot.
    Gamepad BACK   let go of the robot this gamepad has
    Gamepad X      change how this driver's robot drives: 1 one stick, 2 two-stick arcade,
                   3 tank (remembered per robot in field_settings.json)
    C              clear all gamepad claims
    A              autonomous on/off;  Left/Right = autonomous length (Shift = 5 s steps)
    I              blink every robot on the field
    SPACE          start the match on every connected robot (goes to the match screen)
    ESC            quit (stops every robot)

Match screen
    SPACE          start the match (again, after a stop)
    R              stop the match on every robot; they wait for a new START
    Tab            back to the setup screen (only between matches)
    Gamepad START/BACK do NOT start or stop the match here: only the laptop does.

Gamepads must be standard ones that Windows knows (Xbox style). Plug them in by USB or an
Xbox Wireless Adapter, not Bluetooth (Bluetooth gamepads share the radio with the robots).

Each robot gets its own Bluetooth sender, so all robots get ~8 gamepad lines a second at
the same time (measured with 2 robots, 2026-11-20). The robots need no changes: they get
exactly what pc_controller.py sends.

Install once:   pip install bleak pygame-ce
"""

import asyncio
import json
import math
import os
import sys
import time

import pygame
from bleak import BleakClient, BleakScanner

import pc_controller as pc   # same gamepad message, same settings files as the driver station

try:
    import pygame._sdl2.controller as sdl_controller
except ImportError:
    sdl_controller = None

MAX_ROBOTS = 3
FPS = 60
HERE = os.path.dirname(os.path.abspath(__file__))
FIELD_FILE = os.path.join(HERE, "field_settings.json")   # which robots were on the field last time

SLOT_COLORS = [(200, 60, 60), (50, 110, 210), (60, 160, 80)]   # slot 1 red, 2 blue, 3 green
SLOT_NAMES = ["Red", "Blue", "Green"]
# What each robot's own RGB status light shows for its spot (pure colors read best on an LED)
LED_COLORS = [(255, 0, 0), (0, 40, 255), (0, 255, 0)]

WHITE, GREY, BG = pc.WHITE, pc.GREY, pc.BG
C_PANEL = (38, 40, 48)
C_WARN = (255, 200, 60)
C_BAD = (255, 110, 110)
C_OK = (90, 210, 120)


# ---------------------------------------------------------------- gamepads
class Gamepad:
    """One standard gamepad (SDL mapping), read by the names the robot code uses."""

    def __init__(self, index):
        self.js = pygame.joystick.Joystick(index)
        self.id = self.js.get_instance_id()
        self.name = self.js.get_name()
        self.ctrl = None
        if sdl_controller and sdl_controller.is_controller(index):
            self.ctrl = sdl_controller.Controller(index)
        self.prev_start = self.prev_back = self.prev_x = False

    def read(self):
        if not self.ctrl:
            return pc.App.empty_pad()
        holder = type("H", (), {})()    # pc.App.read_standard_pad only needs .ctrl
        holder.ctrl = self.ctrl
        return pc.App.read_standard_pad(holder)

    def edges(self):
        """(START, BACK, X) - each True only on the frame it was pressed."""
        if not self.ctrl:
            return False, False, False
        st = bool(self.ctrl.get_button(pygame.CONTROLLER_BUTTON_START))
        bk = bool(self.ctrl.get_button(pygame.CONTROLLER_BUTTON_BACK))
        x = bool(self.ctrl.get_button(pygame.CONTROLLER_BUTTON_X))
        out = (st and not self.prev_start, bk and not self.prev_back, x and not self.prev_x)
        self.prev_start, self.prev_back, self.prev_x = st, bk, x
        return out


# ---------------------------------------------------------------- one robot on the field
class Slot:
    """A robot on the field: its Bluetooth link, its sender task, its gamepad."""

    def __init__(self, number, name, field):
        self.n, self.name, self.field = number, name, field
        self.color, self.cname = SLOT_COLORS[number], SLOT_NAMES[number]
        self.gamepad = None          # Gamepad that drives this robot
        self.drive_mode = field.saved_modes.get(name, 2)   # 1 one stick, 2 two-stick arcade, 3 tank
        self.pad = pc.App.empty_pad()
        self.latched = set()         # buttons pressed since the last line went out
        self.commands = []           # text to send before the next gamepad line
        self.connected = False
        self.status = "Waiting to connect"
        self.state = "?"             # robot's STATE: WAITING / AUTO / TELEOP
        self.auto_end = None         # when this robot says its autonomous ends (time.monotonic)
        self.error = None
        self.sent = []               # send times, for the lines/s display
        self.rx = ""
        self.task = None
        self.stop = False

    # --- what the main loop calls
    def color_line(self):
        """COLOR,<r>,<g>,<b> for this robot's spot (at most 16 bytes)."""
        r, g, b = LED_COLORS[self.n]
        return f"COLOR,{r},{g},{b}\n"

    def move_to(self, spot):
        """Another spot on the field: new color on screen and on the robot's light, right away.
        The robot stays connected and keeps its gamepad and drive style."""
        self.n, self.color, self.cname = spot, SLOT_COLORS[spot], SLOT_NAMES[spot]
        self.queue(self.color_line())
        self.queue("BLINK\n")          # flashes the new color so everyone sees which robot moved

    def queue(self, text):
        self.commands.append(text)

    def update_pad(self, pad):
        self.pad = pad
        for b in pc.PAD_BUTTONS:
            if pad[b]:
                self.latched.add(b)  # a tap between two lines is still sent once

    def rate(self):
        now = time.monotonic()
        self.sent = [t for t in self.sent if now - t < 2.0]
        return len(self.sent) / 2.0

    # --- Bluetooth
    def heard(self, _sender, data):
        self.rx += data.decode(errors="ignore")
        *lines, self.rx = self.rx.split("\n")
        for line in lines:
            line = line.strip()
            if line.startswith("STATE,"):
                parts = line.split(",")
                self.state = parts[1]
                if self.state == "AUTO" and len(parts) > 2 and parts[2].isdigit():
                    self.auto_end = time.monotonic() + int(parts[2]) / 1000   # the robot's own clock
            elif line.startswith("ERR,"):
                self.error = line.split(",")[1]

    async def run(self):
        """Connect, then send: queued commands first, then the gamepad line, as fast as the robot answers."""
        while not self.stop:
            self.connected, self.state = False, "?"
            device = self.field.found.get(self.name, (None, 0, None))[2]
            if device is None:
                self.status = "Looking for it..."
                await asyncio.sleep(0.5)
                continue
            client = BleakClient(device)
            try:
                self.status = "Connecting..."
                await client.connect(timeout=10.0)
                self.rx = ""
                await client.start_notify(pc.NUS_TX_UUID, self.heard)
                self.connected, self.status = True, "Connected"
                self.commands.insert(0, f"MODE,{self.drive_mode}\n")   # this robot's drive style
                self.commands.insert(0, self.color_line())             # its light shows its field color
                while client.is_connected and not self.stop:
                    while self.commands:     # one write each, so every write stays within 20 bytes
                        text = self.commands.pop(0)
                        await client.write_gatt_char(pc.NUS_RX_UUID, text.encode(), response=True)
                    pad = dict(self.pad)
                    for b in self.latched:
                        pad[b] = True
                    self.latched.clear()
                    if not self.field.drive_ok(self):
                        pad = pc.App.empty_pad()      # never moves outside a match screen
                    await client.write_gatt_char(pc.NUS_RX_UUID, pc.App.pad_line(pad).encode(), response=True)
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
                        await client.write_gatt_char(pc.NUS_RX_UUID, b"STOP\nBYE\n", response=True)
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


# ---------------------------------------------------------------- the field program
class Field:
    def __init__(self):
        pygame.init()
        pygame.joystick.init()
        if sdl_controller:
            sdl_controller.init()
        self.screen = pygame.display.set_mode((1000, 700))
        pygame.display.set_caption("MPRobotics GameField - up to 3 robots")
        self.font = pygame.font.SysFont("consolas", 17)
        self.font_small = pygame.font.SysFont("consolas", 14)
        self.font_mid = pygame.font.SysFont("arial", 26, bold=True)
        self.font_big = pygame.font.SysFont("arial", 48, bold=True)
        self.font_huge = pygame.font.SysFont("consolas", 96, bold=True)
        self.robots = pc.App.load_robots()                  # nicknames
        self.match_settings = pc.App.load_match_settings()  # shared with the driver station
        self.found = {}                                     # name -> (rssi, last seen, device)
        self.spots = [None] * MAX_ROBOTS                    # fixed spots: Red, Blue, Green (Slot or None)
        self.gamepads = {}                                  # instance id -> Gamepad
        self.page = "SETUP"
        self.match_on = False
        self.match_start = None      # time.monotonic() at START
        self.auto_secs = 0
        self.teleop_start = None
        self.message = ""
        self.quit = False
        for i in range(pygame.joystick.get_count()):
            self.add_gamepad(i)
        self.last_field, self.saved_modes = self.load_field()

    @property
    def slots(self):
        """The robots on the field, in spot order (Red, Blue, Green), empty spots skipped."""
        return [s for s in self.spots if s is not None]

    # ---------- saved field
    @staticmethod
    def load_field():
        """(robot name or None for each spot last time, {robot: drive mode})."""
        try:
            with open(FIELD_FILE, encoding="utf-8") as f:
                data = json.load(f)
            modes = {k: v for k, v in data.get("drive_modes", {}).items() if v in pc.DRIVE_MODES}
            spots = data.get("spots")
            if not isinstance(spots, list):                # older file: a plain list of robots
                spots = list(data.get("robots", []))
            spots = (spots + [None] * MAX_ROBOTS)[:MAX_ROBOTS]
            return spots, modes
        except (OSError, ValueError, AttributeError):
            return [None] * MAX_ROBOTS, {}

    def save_field(self):
        with open(FIELD_FILE, "w", encoding="utf-8") as f:
            for s in self.slots:
                self.saved_modes[s.name] = s.drive_mode
            json.dump({"spots": [s.name if s else None for s in self.spots],
                       "robots": [s.name for s in self.slots],          # older programs read this
                       "drive_modes": self.saved_modes}, f, indent=2)

    # ---------- helpers
    def label(self, name):
        nick = self.robots["names"].get(name)
        return f"{nick} ({name})" if nick else name

    def visible(self):
        now = time.monotonic()
        names = [n for n, (_r, seen, _d) in self.found.items() if now - seen < pc.ROBOT_LIST_SECONDS]
        on_field = [s.name for s in self.slots]
        return sorted(set(names) | set(on_field), key=lambda n: (self.robots["names"].get(n, "~"), n))

    def drive_ok(self, slot):
        """Gamepads only reach the robots on the match screen."""
        return self.page == "MATCH"

    def add_gamepad(self, index):
        try:
            g = Gamepad(index)
        except pygame.error:
            return
        self.gamepads[g.id] = g
        kind = "standard" if g.ctrl else "NOT a standard gamepad - it can't drive here"
        print(f"Gamepad: {g.name} ({kind})")

    def remove_gamepad(self, instance_id):
        g = self.gamepads.pop(instance_id, None)
        for s in self.slots:
            if s.gamepad is g:
                s.gamepad = None

    # ---------- robots on the field
    def place(self, name, spot):
        """Put a robot that isn't on the field into an empty spot and connect to it."""
        slot = Slot(spot, name, self)
        slot.task = asyncio.ensure_future(slot.run())
        self.spots[spot] = slot

    def press_robot(self, name):
        """A robot's number key on the setup screen: first free spot, then the next free
        spot each press, then off the field when there is no free spot after it."""
        slot = next((s for s in self.slots if s.name == name), None)
        if slot is None:
            free = next((i for i, s in enumerate(self.spots) if s is None), None)
            if free is None:
                self.message = "All spots are full. Press a robot's number until it leaves the field."
                return
            self.place(name, free)
            self.message = f"{self.label(name)} -> {SLOT_NAMES[free]}"
        elif self.match_on:
            self.message = "Stop the match (R) before moving robots."
            return
        else:
            nxt = next((i for i in range(slot.n + 1, MAX_ROBOTS) if self.spots[i] is None), None)
            self.spots[slot.n] = None
            if nxt is None:
                asyncio.ensure_future(slot.close())
                self.message = f"{self.label(name)} is off the field ({slot.cname} is free)"
            else:
                slot.move_to(nxt)
                self.spots[nxt] = slot
                self.message = f"{self.label(name)} -> {slot.cname}"
        self.save_field()

    def claim(self, gamepad):
        """Gamepad START on the setup screen: take the next robot without a gamepad."""
        if not gamepad.ctrl or not self.slots:
            return
        mine = next((i for i, s in enumerate(self.slots) if s.gamepad is gamepad), -1)
        order = self.slots[mine + 1:] + self.slots[:mine + 1]
        for s in order:
            if s.gamepad is None:
                if mine >= 0:
                    self.slots[mine].gamepad = None
                s.gamepad = gamepad
                s.queue("BLINK\n")
                try:
                    gamepad.ctrl.rumble(0.6, 0.6, 400)   # the driver feels which pad just claimed
                except Exception:
                    pass
                self.message = f"{gamepad.name} now drives {s.cname} - {self.label(s.name)}"
                return
        self.message = "Every robot already has a gamepad. BACK on a gamepad lets go of its robot."

    def cycle_mode(self, gamepad):
        """Gamepad X on the setup screen: next drive style for this driver's robot."""
        slot = next((s for s in self.slots if s.gamepad is gamepad), None)
        if slot is None:
            self.message = "Press START first to claim a robot, then X to pick how it drives."
            return
        slot.drive_mode = slot.drive_mode % 3 + 1
        slot.queue(f"MODE,{slot.drive_mode}\n")
        self.save_field()
        self.message = f"{slot.cname} drives with: {slot.drive_mode} {pc.DRIVE_MODES[slot.drive_mode]}"

    def release(self, gamepad):
        for s in self.slots:
            if s.gamepad is gamepad:
                s.gamepad = None
                self.message = f"{s.cname} has no gamepad now."

    # ---------- the match
    def start_match(self):
        ready = [s for s in self.slots if s.connected]
        if not ready:
            self.message = "No robot is connected yet."
            return
        if self.match_on:
            return
        s = self.match_settings
        self.auto_secs = s["auto_seconds"] if s["auto_enabled"] else 0
        for slot in ready:
            slot.error, slot.auto_end = None, None
            slot.queue(slot.color_line())
            slot.queue(f"MODE,{slot.drive_mode}\n")
            slot.queue(f"AUTO,{self.auto_secs}\nSTART\n")
        self.match_on, self.match_start, self.teleop_start = True, time.monotonic(), None
        if self.auto_secs == 0:
            self.teleop_start = self.match_start
        self.page = "MATCH"
        missing = [x.cname for x in self.slots if not x.connected]
        self.message = ("Started without: " + ", ".join(missing)) if missing else ""

    def stop_match(self):
        for s in self.slots:
            s.queue("RESET\n")
        self.match_on = False
        self.message = "Match stopped. SPACE = new match, Tab = setup."

    def clock(self):
        """('AUTO', seconds left) or ('TELEOP', seconds since teleop began) or (None, 0)."""
        if not self.match_on:
            return None, 0
        now = time.monotonic()
        left = self.auto_secs - (now - self.match_start)          # the laptop's own count
        in_auto = [s for s in self.slots if s.connected and s.state == "AUTO" and s.auto_end]
        if in_auto:                                               # follow the robots when they report
            left = max(s.auto_end for s in in_auto) - now
        if self.auto_secs > 0 and left > 0:
            return "AUTO", left
        if self.teleop_start is None:
            self.teleop_start = now
        return "TELEOP", now - self.teleop_start

    # ---------- input
    def keys(self, event):
        k = event.key
        if k == pygame.K_ESCAPE:
            self.quit = True
        elif k == pygame.K_SPACE:
            self.start_match()
        elif k == pygame.K_r and self.match_on:
            self.stop_match()
        elif k == pygame.K_i:
            for s in self.slots:
                s.queue("BLINK\n")
        elif k == pygame.K_TAB:
            if self.match_on:
                self.message = "Stop the match (R) first."
            else:
                self.page = "SETUP" if self.page == "MATCH" else "MATCH"
        elif self.page == "SETUP" and not self.match_on:
            s = self.match_settings
            lo, hi = pc.AUTO_SECONDS_RANGE
            if pygame.K_1 <= k <= pygame.K_9:
                names = self.visible()
                i = k - pygame.K_1
                if i < len(names):
                    self.press_robot(names[i])
            elif k == pygame.K_c:
                for slot in self.slots:
                    slot.gamepad = None
                self.message = "All gamepad claims cleared."
            elif k == pygame.K_a:
                s["auto_enabled"] = not s["auto_enabled"]
                self.save_match_settings()
            elif k in (pygame.K_LEFT, pygame.K_RIGHT):
                step = 5 if event.mod & pygame.KMOD_SHIFT else 1
                s["auto_seconds"] = max(lo, min(hi, s["auto_seconds"] + (step if k == pygame.K_RIGHT else -step)))
                self.save_match_settings()

    def save_match_settings(self):
        with open(pc.MATCH_SETTINGS_FILE, "w", encoding="utf-8") as f:
            json.dump(self.match_settings, f, indent=2)

    def poll(self):
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                self.quit = True
            elif event.type == pygame.KEYDOWN:
                self.keys(event)
            elif event.type == pygame.JOYDEVICEADDED:
                self.add_gamepad(event.device_index)
            elif event.type == pygame.JOYDEVICEREMOVED:
                self.remove_gamepad(event.instance_id)
        for g in self.gamepads.values():
            start, back, x = g.edges()
            if self.page == "SETUP" and not self.match_on:
                if start:
                    self.claim(g)
                if back:
                    self.release(g)
                if x:
                    self.cycle_mode(g)
        for s in self.slots:
            s.update_pad(s.gamepad.read() if s.gamepad else pc.App.empty_pad())

    # ---------- screen
    def text(self, s, x, y, color=WHITE, font=None):
        self.screen.blit((font or self.font).render(s, True, color), (x, y))

    def center(self, s, y, font, color=WHITE, rect=None):
        surf = font.render(s, True, color)
        r = rect or self.screen.get_rect()
        self.screen.blit(surf, surf.get_rect(center=(r.centerx, y)))

    def draw_banner(self):
        box = pygame.Rect(12, 10, self.screen.get_width() - 24, 170)
        phase, t = self.clock()
        if phase == "AUTO":
            ending = t <= pc.GET_READY_SECONDS
            pygame.draw.rect(self.screen, pc.C_AUTO_END if ending else pc.C_AUTO, box, border_radius=12)
            self.center("AUTONOMOUS", 38, self.font_mid, rect=box)
            self.center(pc.clock(math.ceil(t)), 105, self.font_huge, rect=box)
            self.center("GET READY TO DRIVE!" if ending else "Hands off the controllers", 160, self.font_mid, rect=box)
        elif phase == "TELEOP":
            if t < pc.PICKUP_SECONDS:
                flash = int(t * 4) % 2 == 0
                pygame.draw.rect(self.screen, pc.C_PICKUP if flash else WHITE, box, border_radius=12)
                self.center("PICK UP CONTROLLERS!", 85, self.font_big, WHITE if flash else pc.C_TELEOP, rect=box)
            else:
                pygame.draw.rect(self.screen, pc.C_TELEOP, box, border_radius=12)
                self.center("DRIVER CONTROL", 38, self.font_mid, rect=box)
                self.center(pc.clock(t), 105, self.font_huge, rect=box)
                self.center("R = stop the match", 160, self.font_mid, rect=box)
        else:
            pygame.draw.rect(self.screen, pc.C_READY, box, border_radius=12)
            ready = sum(s.connected for s in self.slots)
            self.center("FIELD READY" if ready else "NO ROBOTS CONNECTED", 55, self.font_big, rect=box)
            s = self.match_settings
            auto = f"Autonomous {s['auto_seconds']} s" if s["auto_enabled"] else "Autonomous OFF"
            self.center(f"{ready} of {len(self.slots)} robots connected   |   {auto}   |   SPACE = start all", 125,
                        self.font_mid, rect=box)

    def draw_panels(self, top):
        w = (self.screen.get_width() - 24 - 2 * 12) // MAX_ROBOTS
        for i in range(MAX_ROBOTS):
            x = 12 + i * (w + 12)
            box = pygame.Rect(x, top, w, 300)
            s = self.spots[i]
            if s is None:
                pygame.draw.rect(self.screen, C_PANEL, box, 2, border_radius=10)
                pygame.draw.rect(self.screen, SLOT_COLORS[i], (x, top, w, 6), border_top_left_radius=10,
                                 border_top_right_radius=10)
                self.center(f"{SLOT_NAMES[i]}: empty", top + 140, self.font_mid, GREY, rect=box)
                continue
            pygame.draw.rect(self.screen, C_PANEL if s.connected else (30, 30, 34), box, border_radius=10)
            pygame.draw.rect(self.screen, s.color, (x, top, w, 34), border_top_left_radius=10, border_top_right_radius=10)
            nick = self.robots["names"].get(s.name, "")
            self.text(f"{s.cname}  {nick or s.name}"[:28], x + 10, top + 7, WHITE, self.font_mid if len(nick) < 14 else self.font)
            y = top + 46
            self.text(s.name, x + 10, y, GREY); y += 26
            conn_color = C_OK if s.connected else C_WARN
            self.text(s.status[:30], x + 10, y, conn_color); y += 26
            state = {"WAITING": "Ready (waiting)", "AUTO": "Autonomous", "TELEOP": "Driver control"}.get(s.state, "-")
            self.text(f"Robot: {state}", x + 10, y); y += 26
            self.text(f"Updates: {s.rate():.1f} / s" if s.connected else "Updates: -", x + 10, y, GREY); y += 26
            self.text(f"Drive: {s.drive_mode} {pc.DRIVE_MODES[s.drive_mode]}", x + 10, y, (190, 200, 230)); y += 30
            setup = self.page == "SETUP" and not self.match_on
            if s.gamepad:
                self.text("Gamepad:", x + 10, y); y += 22
                self.text(s.gamepad.name[:30], x + 10, y, C_OK, self.font_small); y += 22
                if setup:   # what this driver can still do here
                    self.text("X = drive style   BACK = let go", x + 10, y, GREY, self.font_small)
                else:
                    held = " ".join(b.upper() for b in pc.PAD_BUTTONS if s.pad[b])
                    p = s.pad
                    self.text(f"LY{p['left_y']:+.1f} RX{p['right_x']:+.1f} {held}"[:32], x + 10, y, GREY, self.font_small)
            else:
                self.text("No gamepad", x + 10, y, C_WARN); y += 22
                if setup:
                    self.text("A driver presses START to claim it", x + 10, y, GREY, self.font_small)
            if s.error:
                pygame.draw.rect(self.screen, (120, 30, 30), (x + 6, top + 262, w - 12, 32), border_radius=6)
                self.center(f"ROBOT CODE ERROR ({s.error.lower()})", top + 278, self.font, C_BAD, rect=box)

    def draw_setup_lists(self, top):
        """Setup screen, below the panels: robots | gamepads | how to set up."""
        head = lambda s, x: self.text(s, x, top, WHITE, self.font_mid)

        # Column 1: robots that are on
        head("Robots", 16)
        self.text("number key = next free spot, then off", 16, top + 32, GREY, self.font_small)
        on_field = {s.name: s for s in self.slots}
        for i, name in enumerate(self.visible()[:8]):
            y = top + 54 + i * 23
            color = on_field[name].color if name in on_field else WHITE
            self.text(f"{i + 1}  {self.label(name)}"[:30], 16, y, color)
            if name in on_field:
                self.text(on_field[name].cname, 280, y, color)
        if not self.visible():
            dots = "." * (int(time.monotonic() * 2) % 4)
            self.text(f"Searching{dots}", 16, top + 54)

        # Column 2: gamepads and which robot each one drives
        pads = list(self.gamepads.values())
        head(f"Gamepads ({len(pads)})", 345)
        self.text("plug in by USB", 345, top + 32, GREY, self.font_small)
        for i, g in enumerate(pads[:6]):
            owner = next((s for s in self.slots if s.gamepad is g), None)
            y = top + 54 + i * 23
            if not g.ctrl:
                self.text(f"{i + 1}  not a standard pad", 345, y, C_BAD)
            else:
                self.text(f"{i + 1}  " + (f"drives {owner.cname}" if owner else "no robot yet"), 345, y,
                          owner.color if owner else GREY)

        # Column 3: how to set up
        box = pygame.Rect(640, top - 4, self.screen.get_width() - 652, 254)
        pygame.draw.rect(self.screen, C_PANEL, box, border_radius=10)
        x, y = box.x + 12, box.y + 8
        self.text("How to set up", x, y, WHITE, self.font_mid); y += 34
        self.text("Each driver, on their gamepad:", x, y, C_WARN, self.font_small); y += 20
        for key, what in (("START", "claim the next free robot"),
                          ("", "(again = move to the next one)"),
                          ("BACK", "let go of your robot"),
                          ("X", "change your drive style")):
            self.text(f"{key:6} {what}", x, y, WHITE, self.font_small); y += 18
        y += 8
        self.text("Teacher, on the keyboard:", x, y, C_WARN, self.font_small); y += 20
        for key, what in (("1-9", "robot to next free spot / off"),
                          ("C", "clear all gamepad claims"),
                          ("A, <- ->", "autonomous on/off, length"),
                          ("I", "blink every robot"),
                          ("SPACE", "start the match")):
            self.text(f"{key:9}{what}", x, y, WHITE, self.font_small); y += 18

    def draw(self):
        self.screen.fill(BG)
        if self.page == "SETUP":
            self.center("FIELD SETUP", 26, self.font_mid)
            s = self.match_settings
            auto = f"Autonomous {s['auto_seconds']} s" if s["auto_enabled"] else "Autonomous OFF"
            self.center(f"{auto}   |   SPACE starts the match", 56, self.font, GREY)
            self.draw_panels(80)
            self.draw_setup_lists(396)
            help_line = "SPACE start the match   Tab match screen   ESC quit (stops every robot)"
        else:
            self.draw_banner()
            self.draw_panels(196)
            # Only the keys that work here: claiming and setup keys are off during a match
            help_line = ("R stop all   " if self.match_on else "SPACE start all   Tab setup   ") + "I blink all   ESC quit"
        if self.message:
            limit = 66 if self.page == "SETUP" else 100      # stay clear of the setup box
            self.text(self.message[:limit], 16, self.screen.get_height() - 50, C_WARN)
        self.text(help_line, 16, self.screen.get_height() - 26, GREY)
        pygame.display.flip()

    # ---------- main loop
    async def run(self):
        def heard(device, adv):
            name = adv.local_name or device.name or ""
            if name.startswith("XRP-"):
                self.found[name] = (adv.rssi, time.monotonic(), device)

        scanner = BleakScanner(detection_callback=heard)
        scan_task = asyncio.ensure_future(scanner.start())   # the main loop keeps pumping window messages meanwhile
        restored = False
        try:
            while not self.quit:
                self.poll()
                self.draw()
                if not restored and scan_task.done():
                    # put last time's robots back on the field once they have been heard
                    # (or after 8 s, with whichever of them showed up)
                    wanted = [n for n in self.last_field if n]
                    if all(n in self.found for n in wanted) or pygame.time.get_ticks() > 8000:
                        for spot, name in enumerate(self.last_field):   # each robot back in its own spot
                            if name and name in self.found and self.spots[spot] is None \
                                    and name not in [s.name for s in self.slots]:
                                self.place(name, spot)
                        restored = True
                await asyncio.sleep(1 / FPS)
        finally:
            self.page = "SETUP"          # gamepads stop reaching the robots right away
            for s in self.slots:
                s.queue("RESET\n")
            await asyncio.sleep(0.4)
            await asyncio.gather(*(s.close() for s in self.slots), return_exceptions=True)
            try:
                if scan_task.done():
                    await scanner.stop()
            except Exception:
                pass
            pygame.quit()


if __name__ == "__main__":
    try:
        asyncio.run(Field().run())
    except KeyboardInterrupt:
        pass
    print("Field program closed.")
