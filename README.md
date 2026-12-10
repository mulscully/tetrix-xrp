# MPRobotics GameField: TETRIX robots on the SparkFun XRP

**Version 0.10.0** · [What changed](CHANGELOG.md) · MIT licence

A classroom robotics system from MPRobotics (team 1168) at Malvern Preparatory School. TETRIX MAX robots (and stock XRP kit robots) run on a SparkFun XRP controller and are driven over Bluetooth with Xbox-style controllers.

> **Not affiliated.** This is an independent school project. It is not made, endorsed or supported by Pitsco Education or SparkFun Electronics. TETRIX is a trademark of Pitsco, Inc.; XRP and SparkFun are trademarks of their respective owners. The names are used only to say which products this works with.

## The three parts

| Part | Who uses it | Where |
|---|---|---|
| **Student web page** | Students, on Windows, Mac or Chromebook | **https://mulscully.github.io/tetrix-xrp/** in Chrome or Edge. Nothing to install. One robot: practice matches, robot info, controller test, servo and Motor 3/4 controls sent by USB cable, and a code view. |
| **MPRobotics GameField** | Teachers, on Windows | The `MPRobotics GameField` folder from the [latest release](https://github.com/mulscully/tetrix-xrp/releases/latest), or built from `app/`. Runs a match for up to 3 robots, or practice with one. |
| **Robot code** | Every robot | `robot/`: the library (`tetrix.py`), the match engine (`tetrix_engine.py`) and the student file (`tetrix_match.py`). |

## Quick start

**Teachers: set up a robot** (once, and again for each new version)
1. Install Python 3 and `pip install mpremote pyserial`.
2. Plug the robot in by USB, close the XRP website, and run `python laptop\update_robot.py`. It backs up the robot's files, copies the new robot code, and keeps the student's own `tetrix_match.py`.

**Students: drive**
1. Turn the robot on and keep it still for 2 seconds.
2. Open the student web page in Chrome, click **Connect to a robot**, and pick it.
3. **Drive** with a controller or the arrow keys; **Stop** or the Space bar stops it.

**Students: write code** in `tetrix_match.py` (the XRP website, signed out): `autonomous(bot)` runs by itself at the start, `teleop(bot, pad)` runs during driver control. The web page's **Controls** section can write servo code into `teleop()` for you.

## Hardware

- SparkFun XRP Controller (RP2350), MicroPython 1.28 or newer, XRPLib.
- TETRIX MAX motors through an MDD10A driver and our adapter board (V1 or V2), or a stock XRP kit robot.
- Up to 4 servos on the XRP's servo ports (position or continuous), and small motors on its Motor 3 and Motor 4 ports (not Motor 3 on a V1 board). Servos and motors need the robot's battery switched on: the USB cable alone doesn't power them.
- Xbox-style controllers (USB or Xbox Wireless Adapter).

## Repository

| Folder | What's in it |
|---|---|
| `robot/` | Robot code (copied to the robot) |
| `web/` | Student web page (published automatically to GitHub Pages) |
| `app/` | MPRobotics GameField source and build script |
| `laptop/` | Robot update tool and the older Python field programs (backup) |
| `document/` | Work summary and pictures |
| `reference/` | Board notes and datasheets |
| `HANDOFF.md` | Detailed project notes and status |

---

# Older detailed notes

The sections below are from the first weeks of the project (November 2026). They describe the Python driver station and field program, which still work as a backup.

## Where each file goes

| File | Where it lives | Runs on |
|---|---|---|
| `robot/tetrix.py` | Robot, main folder: `/tetrix.py` | Robot (library: motors, encoders, gyro) |
| `robot/tetrix_engine.py` | Robot, main folder: `/tetrix_engine.py` | Robot (the match engine: Bluetooth, timer, safety stops, status light; students never edit it) |
| `robot/tetrix_match.py` | Robot, main folder: `/tetrix_match.py` | Robot (the student file: `autonomous` and `teleop`; the launcher runs this) |
| `/main.py` on the robot | Written by the XRP website, not by us | Robot (launcher) |
| `laptop/pc_controller.py` | Any folder on the laptop | Laptop (regular Python 3) |

### How the robot decides what to run

The robot's `/main.py` is a small launcher that the XRP website writes **every time you press Run**. At power-on it runs whichever file was last run from the website. It's currently set to `/tetrix_match.py`.

- To make the robot run something else at power-on, open that file in the website and press Run.
- To switch back to the match program, open `tetrix_match.py` in the website (signed out) and press Run once.

### The "two sets of files" in the website

Both sets are stored on the robot:
- **Signed out:** the robot's main folder (`/`). `tetrix.py` and `tetrix_match.py` are here.
- **Signed in with Google:** your personal folder on the robot, `/gusers/losinski/` (it currently holds `Square_Test`).

`from tetrix import TetrixBot` always loads `/tetrix.py` from the main folder, whichever view you're in. Keep a single `tetrix.py` there.

Backups of everything that was on the robot before these changes (2026-11-17) are in `backup/robot-2026-11-17/`.

## Adapter boards

![V2 board (left) and V1 board (right)](document/images/v1_v2_boards.jpg)

- **V1** ("XRP Interface Board V0.9a", right): encoders on GP20-23, a cable from CN3 to the MDD10A. Robot setting `board="V1"`.
- **V2** (left, arrived 2026-12-01): encoders on GP12-15 through a second header (U2); CN3 is a socket that plugs straight into the MDD10A; extra connectors CN4 (RGB OUT for an LED strip), CN5 (GND, 3V3, IO20-23) and CN6 (GND, 3V3, IO44, IO45; 3.3 V only). Robot setting `board="V2"`.
- A stock XRP kit robot needs no adapter board: `board="XRP"`.

Details: `reference/V2_board_layout_notes.md`.

## Laptop setup (once per laptop)

1. Install Python 3 from python.org (tick "Add Python to PATH").
2. In a terminal: `pip install bleak pygame-ce`
3. The laptop needs Bluetooth **turned on**. A desktop without Bluetooth needs a USB Bluetooth adapter. No pairing in Windows settings is needed.

## Running a match

1. Put the robot down and turn it on. **Keep it still** for about 2 seconds while the gyro calibrates.
2. Make sure the XRP website is **not** connected to this robot by Bluetooth. Only one connection at a time.
3. On the laptop: `python pc_controller.py`. The **Choose a robot** screen lists every robot that's on and not already taken by another laptop. The one this laptop used last is highlighted. Press its number (or arrows + ENTER, or D-pad + START) to connect.
   (`python pc_controller.py XRP-220ec` still connects straight to one robot.)
4. The robot's light blinks blue when the laptop connects, so you can check it's the right robot. Press **I** to blink it again. The window shows a blue **READY** box.
5. Press **SPACE** (window selected) or the gamepad **START** button. The orange **AUTONOMOUS** box counts down from 0:20. It turns red with **GET READY TO DRIVE!** for the last 5 seconds.
6. When **PICK UP CONTROLLERS!** flashes, teleop has started. With the standard student code the left stick drives forward/back and the right stick turns; the arrow keys always work too. The green box shows the driving time. The line under it shows what the gamepad is sending, or **ROBOT CODE ERROR** if the student code crashed (the robot stops; the error is printed in the XRP website console).
7. Press **R** (or gamepad **BACK**) at any time to stop the match. The robot stops and goes back to READY; press SPACE for the next match.
8. Press **N** to disconnect and pick a different robot. Press **ESC** or close the window to quit. The robot also stops within half a second if the laptop disconnects.

## Windows app: MPRobotics GameField (new, 2026-12-08)

A Windows version of the field program with drag and drop: `app/dist/MPRobotics GameField/MPRobotics GameField.exe` (copy that folder to any laptop; no Python needed). Drag robots and controllers onto Red, Blue and Green, pick each spot's drive style with the mouse, and use the menus for autonomous settings and saved field layouts. `MPRobotics GameField (demo).bat` in that folder opens it with pretend robots and controllers. Details: `app/README_app.txt`. Not yet tested with real robots and controllers; the Python field program below stays as the backup.

## Field program: up to 3 robots on one laptop

`python laptop\field_controller.py` runs one match for up to 3 robots, each with its own gamepad, and starts them all at the same moment. `pc_controller.py` stays for practice with one robot. Close any driver station or XRP website connected to the robots first.

1. **Setup screen.** Every robot that's on is listed. The field has three fixed spots: Red, Blue, Green. Press a robot's number to put it in the **first free spot**; each press after that moves it to the **next free spot**, and when there is no free spot after it, the press takes it **off the field**. A robot that moves keeps its connection, gamepad and drive style; its light changes to the new color and blinks. Taking a robot off leaves its spot empty (no other robot moves). Last time's robots come back in the same spots automatically.
   - Each robot's RGB light shows its spot's color (robots with the 2026-12-01 files): solid while waiting, flashing during the match. It goes back to orange when the field program lets go of it.
2. **Claim gamepads.** Each driver presses **START** on their gamepad: it takes the first robot without a gamepad, that robot blinks blue and the gamepad rumbles. START again moves to the next free robot; **BACK** lets go; **C** clears all claims. Then **X** on the gamepad cycles that robot's drive style (1 One stick, 2 Two-stick arcade, 3 Tank), shown on its panel and remembered per robot.
3. **Autonomous:** **A** turns it on/off, Left/Right sets the length (Shift = 5 s). Shared with the driver station's settings.
4. **SPACE** starts the match on every connected robot. One shared countdown, then PICK UP CONTROLLERS and driver control. Each robot's panel shows its connection, state, updates per second and any ROBOT CODE ERROR.
5. **R** stops every robot; SPACE starts the next match; **Tab** goes back to setup between matches. **I** blinks every robot. **ESC** quits and stops every robot.

The setup screen lists all of these in a **How to set up** box, and each robot's panel shows what its driver can still do (START to claim, or X / BACK once claimed). The match screen shows only the keys that work during a match (R, I, ESC): claiming, letting go and drive style only work on the setup screen. Gamepad START/BACK don't start or stop the match in the field program; only the laptop does. Use standard (Xbox-style) gamepads on USB or an Xbox Wireless Adapter, not Bluetooth gamepads (they share the radio with the robots). Each robot gets its own Bluetooth sender: with 2 robots at once each still gets ~8 updates a second (`python laptop\rate_test.py <robot names>` measures it).

## Match settings

Press **S** on the READY screen (between matches) to open **Match settings**:

- **Drive**: 1 One stick (left stick drives and turns), 2 Two-stick arcade (left stick drives, right stick turns), 3 Tank (one stick per side). Sent to the robot at once; the student code's `bot.drive_pad(pad)` follows it. The arrow keys follow it too.

- **Autonomous** ON/OFF. With it OFF, START goes straight to driver control.
- **Autonomous length**, 1 to 120 seconds (Left/Right = 1 s, Shift + Left/Right = 5 s).

Settings are saved on that laptop in `laptop/match_settings.json` and sent to the robot each time a match starts, so any robot uses the laptop's settings. The READY screen shows the current choice. A robot that never receives a setting uses `AUTO_SECONDS` (20 s) from `tetrix_match.py`.

## Robot status light

The RGB light on the XRP board works like an FRC robot's signal light:

| Light | Meaning |
| --- | --- |
| Short orange blip every 2 s | Robot is on, no laptop connected |
| Solid orange | Laptop connected, READY |
| Flashing orange | Match running (autonomous or teleop) |
| Fast blue blinking (2.5 s) | A laptop just connected, or pressed **I** to identify the robot |

Only the RGB light is used. The board's small STAT light is wired to the radio chip, and switching it stops Bluetooth, so the code leaves it alone.

**Extra light on RGB OUT (V2 board, CN4):** RGB OUT carries on from the XRP's own light, so a NeoPixel plugged in there shows the same status. The robot writes the board's light plus `RGB_OUT_LEDS` more (top of `tetrix_engine.py`; 1 by default, for the single RGB light planned for CN4; set it to the strip's LED count for a strip). A strip on a *different* GPIO pin instead uses `STATUS_LIGHT_PIN` and `STATUS_LIGHT_LEDS`. Colors are `STATUS_COLOR` and `IDENTIFY_COLOR`.

## Several robots and laptops

- Each robot's Bluetooth name (`XRP-xxxxx`) never changes. Label each robot with it.
- On the **Choose a robot** screen, highlight a robot and press **E** to give it a nickname such as "Red 1". Nicknames are saved in `laptop/robots.json`. Copy that file to the other laptops so every laptop shows the same nicknames.
- A robot connected to a laptop stops showing up in everyone else's list, so two laptops can't take the same robot.
- **Robot missing from the list?** Press the **USER** button on the XRP board. The robot hangs up on any laptop it thinks is connected and shows up again within a few seconds (blue blink to confirm). It also does this by itself if a connected laptop sends nothing for 10 seconds, and right away when a driver station closes or presses N.
- Xbox-style gamepads (and others Windows knows) need no setup: **G** shows every stick and button by the name the robot code uses. A gamepad Windows doesn't recognize can be calibrated (**G**, then **C**) and then drives with one stick but sends no buttons; that calibration is saved in `laptop/gamepad_settings.json`, which can be copied between laptops.

## Student code

Students edit one file, `tetrix_match.py`, in the XRP website (signed out, main folder) and press **Run**. Then they disconnect the website and connect the driver station. The file has two functions:

- `autonomous(bot)`: runs by itself at the start of the match and is cut off when autonomous time runs out.
- `teleop(bot, pad)`: called about 10 times a second during driver control with the gamepad in `pad` (`pad.left_y`, `pad.right_x`, `pad.a`, `pad.right_trigger`, ..., `pad.was_pressed("x")`). It starts with `bot.drive_pad(pad)`, which drives the way the driver station's Drive setting says; students may change the drive and add mechanisms, e.g. `bot.servo(1).angle(90)` (XRP servo ports 1-4). No `bot.wait`, `time.sleep`, `bot.drive` or loops in `teleop`.

The last line, `run_match(autonomous, teleop, board="V2")`, is the teacher's: `board` is the robot's adapter board (`"V2"`, the default since 2026-12-01, or `"V1"`), or `"XRP"` for a stock XRP kit robot (its own motors on Motor L/R; same student code, driver station and field program). The match engine is `tetrix_engine.py`.

To pause, use `bot.wait(1.5)` instead of `time.sleep(1.5)`. It ends early when time runs out or the match is stopped with R; `time.sleep()` doesn't.

`drive()` and `turn_gyro()` take an optional `timeout=` in seconds and return `True`/`False`:

```python
if not bot.drive(3.0, 0.4, timeout=8):
    print("Didn't make it - maybe blocked")
```

The website can't show `"""` block comments, so use `#` comment lines.

## Settings

`tetrix_match.py` (last line): `run_match(..., board="V1", auto_seconds=20, wait_for_start=True)`.
`tetrix_engine.py`: `WATCHDOG_MS`, `SILENT_LAPTOP_MS`, status light settings.

**The driver station and the robot must match:** the current driver station sends the whole gamepad, which only the new robot files (`tetrix_engine.py` + the new `tetrix_match.py`) understand. A robot still on the old single-file `tetrix_match.py` connects but won't drive. (An old driver station still drives a robot with the new files.)

`pc_controller.py`: `KEY_SPEED`, `DEADZONE`. Gamepad sticks and buttons are set with the Gamepad screen (**G**), not in the code.

## Copying files to the robot over USB (instead of the website)

Easiest: plug in one robot and run `python laptop\update_robot.py`. For a new robot, add its name and board to `ROBOT_BOARDS` at the top of the script (or add `--board XRP` etc.), and add `--set-launcher` if it doesn't start `tetrix_match.py` at power-on yet (the script warns when it doesn't). It finds the robot, picks its board from the list at the top of the script, backs up its files, copies the robot library (and the student file only if the robot has none, or with `--new-student-file`) and restarts it. By hand:

Close the website tab first (it holds the USB port), then:

```
python -m pip install mpremote
python -m mpremote connect COM4 fs cp robot\tetrix.py :tetrix.py + fs cp robot\tetrix_engine.py :tetrix_engine.py + fs cp robot\tetrix_match.py :tetrix_match.py + reset
```

## Troubleshooting

- **"Not found"**: is the robot on? Is the website connected to it by Bluetooth? Close the website or disconnect it.
- **"No Bluetooth adapter found"**: turn Bluetooth on in Windows, or add a USB Bluetooth adapter.
- **Arrow keys do nothing**: click the driver window so it has focus.
- **Stick drives the wrong way**: open the Gamepad screen (**G**). Pushing a stick forward must make its `_y` value positive. If it does, the fix is in the student's `teleop` (e.g. swap or negate values in `bot.arcade(...)`).
- **"failed to access COM4"** with mpremote: the website or Thonny still has the USB port. Close it.
