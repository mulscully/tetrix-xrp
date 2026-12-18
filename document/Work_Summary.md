# TETRIX XRP Robot: Work Summary

Dec 9, 2026 · Louis Osinski

<!-- Copy of the Claude Doc https://claude.ai/artifact/Gkb2nk4boU64MMM9cbwmuH (rev 36). The doc is the original; this file is overwritten from it. -->

## Overview

By November 30, two laptops run two TETRIX robots at the same time, the V2 adapter board is ordered, students program autonomous and gamepad-driven servos in one file from the XRP website, and a field program ran a full 3-robot match from one laptop, including a stock XRP kit robot. Drivers can pick one-stick, two-stick or tank driving. Next: each robot's light shows its field color, then the V2 board's arrival test.

The robots are TETRIX MAX builds (TorqueNADO motors with encoders, 12 V) run by a SparkFun XRP Controller (RP2350) through a Cytron MDD10A motor driver, instead of a TETRIX Prism. School Wi-Fi blocks robot access points, so the laptop link is Bluetooth.

At the start of the day the robot code was in place and tested over USB, but the laptop-to-robot Bluetooth link had never been tried.

## Laptop Bluetooth link

The laptop connected to robot XRP-220ec on the first try and ran a full match: autonomous, then teleop with the arrow keys.

- Installed on the laptop: Python 3.13 with `bleak` (Bluetooth), `pygame-ce` (window and gamepad), and `mpremote` (copying files to the robot over USB).
- The driver station is `laptop/pc_controller.py`. It reuses the XRP's own Bluetooth serial link, so the XRP website's Bluetooth Stop still works.
- Only one device can be connected to a robot at a time: a laptop or the XRP website, not both.

## Match screens and stop/restart

The driver station now shows the match in a large colored box. A match can be stopped and restarted without turning the robot off. Both were tested on the robot and work.

| Screen | Color | When it shows |
| --- | --- | --- |
| READY | Blue | Robot connected and waiting. SPACE or gamepad START begins the match. |
| AUTONOMOUS 0:20 | Orange | Counts down the 20-second autonomous period. Says "Hands off the controllers". |
| GET READY TO DRIVE! | Red | Last 5 seconds of autonomous. |
| PICK UP CONTROLLERS! | Flashing green | First 4 seconds of teleop. |
| DRIVER CONTROL | Green | Teleop, with a clock counting up. |
| NOT CONNECTED | Grey | Laptop is still looking for the robot. |

- **R** (or the gamepad STOP button) stops the match at any point and returns the robot to READY.
- The robot reports the time left in autonomous, so the countdown stays in step with it.
- Students should pause with `bot.wait(seconds)` in `autonomous()` instead of `time.sleep()`. It ends early when time runs out or the match is stopped.

## Gamepad calibration

The robot lurched on its first gamepad test because the code read the wrong stick axes. A calibration screen now fixes this for any gamepad.

- **Cause:** Windows reports the Xbox One Controller with 8 axes and 16 buttons. Left-stick forward/back is axis 2 and left/right is axis 1, but the code assumed axes 1 and 0.
- **Fix:** press **G** for the Gamepad screen. It shows every axis and button live. Press **C** and follow five prompts: let go, stick forward, stick right, the START button, the STOP button.
- Calibration is saved per gamepad model in `laptop/gamepad_settings.json`. For this controller, START is button 11 and STOP is button 7.
- An uncalibrated gamepad can't drive the robot. The arrow keys always work.

## Choosing between several robots

Any laptop can now pick which robot it drives from a list, so three robots and several laptops can share a game. Tested with XRP-220ec.

- Start the driver station with `python laptop\pc_controller.py`. It opens on **Choose a robot**, listing every robot that is on, with signal strength. The robot this laptop used last is highlighted.
- Connect by pressing the robot's number, arrows + ENTER, or D-pad + START.
- **E** gives a robot a nickname such as "Red 1". Nicknames and the last robot used are saved in `laptop/robots.json`.
- **N** disconnects and returns to the list.
- A robot already connected to one laptop drops off every other laptop's list, so two laptops can't take the same robot.
- The robot's light blinks blue when a laptop connects. **I** blinks it again, so students can check they have the right robot.

## Robot disappearing from Bluetooth

Robots sometimes became invisible to every laptop after a laptop disconnected. The real cause, found on November 18, was Windows leaving the Bluetooth link half-open, and it is now fixed three ways.

- **Cause:** after a driver station closed, Windows sometimes kept the link half-open. The robot still believed a laptop was connected (seen for over 27 seconds), so it never advertised its name again. Separately, the XRP's own re-advertising after a disconnect sometimes fails.
- **Fix 1, goodbye message:** the driver station sends `BYE` when it closes or switches robots (N), and the robot hangs up at once. The robot showed up on the very next scan.
- **Fix 2, silence timeout:** if a connected laptop sends nothing for 10 seconds, the robot hangs up by itself.
- **Fix 3, USER button:** pressing USER on the XRP board hangs up on any laptop and advertises again, with a blue blink.
- While nobody is connected, the robot also restarts advertising every 3 seconds.
- A laptop-side bug was fixed too: Windows Bluetooth raised "callbacks are not working" unless the window kept updating while scanning started.

## Added on November 18

Day two added match settings to the driver station, a status light and board-version setting to the robots, and brought up a second robot.

| Feature | How it works | Tested |
| --- | --- | --- |
| Match settings | **S** on the READY screen: autonomous ON/OFF and length (1-120 s). Saved on the laptop, sent to the robot at START. | Yes: OFF goes straight to teleop; 7 s counts down from 7 |
| Status light | Board RGB light: orange blip every 2 s = no laptop, solid orange = connected, flashing = match running, fast blue = identify (on connect or **I**). | Bluetooth side yes; colors not yet checked by eye |
| USER button | Hangs up on any laptop so another can connect; blinks blue. | Not yet pressed |
| Board version | `TetrixBot("V1")` = encoders on GP20-23, `TetrixBot("V2")` = GP12-15. `BOARD` setting at the top of `tetrix_match.py`. V1 stays the default until the V2 board is finished. | V1 yes on both robots |
| Second robot | XRP-4a615 now runs the match program (old files backed up). | Yes |
| Switching robots | One laptop drove both robots, switching with **N**, no restarts. | Yes |
| Gamepad layouts | The same Xbox controller shows 8 or 6 axes depending on how it's connected, so calibrations are saved per layout. | Yes |

- The board's small STAT light is wired to the radio chip, and switching it stopped Bluetooth advertising. The status light uses only the RGB light.
- A development plan with six phases now sets the order of work (next section).

## Development plan

Work follows six phases, one at a time. The checklists are in `DEVELOPMENT_PLAN.md` in the project folder.

| Phase | Goal | Status |
| --- | --- | --- |
| 1 | Two robots on two laptops | Core tests passed Nov 18: two laptops ran both robots at once and swapped robots. A few checks left |
| 2 | Prove the V2 GPIO wiring on one robot (jumper wires) | Done Nov 19 on XRP-220ec |
| 3 | Finish the V2 adapter board in EasyEDA (plugs into both XRP headers and the MDD10A) | Done Dec 1: first board soldered and working on XRP-220ec; V2 is now the default |
| 4 | How students program: the XRP website, autonomous plus joystick-controlled servos and mechanisms | Main test passed Nov 20 on both robots; student guide written |
| 5 | Field program: 3 robots, 3 controllers, 1 laptop | Working: 3-robot match with 3 gamepads, Nov 30 |
| 6 | Extra motors through the servo ports | Later |

## Added on November 19: V2 wiring test

XRP-220ec was jumper-rewired to the V2 pins and drives exactly like a V1 robot. It now runs with `BOARD = "V2"`.

| Check | Result |
| --- | --- |
| Encoders on IO12-15 | Both sides count, independently |
| `drive(1.0)` | Reached target: left 342, right 346 counts (target 353); drove straight |
| `turn_gyro(90)` | Reached target: gyro 90.6 degrees |
| Full match from the driver station | Worked |
| Drive backward with the joystick | Worked |

- The robot's power switch must be ON for the encoders. On USB power alone they get no supply and count nothing, which made the first test look like a wiring fault.
- The V2 board will span both 2x20 headers: GP12-15 are on one, GP16-19 on the other.
- Decided: no extra Bluetooth button on the V2 board; the XRP's own USER button does the job.
- Learned: a robot whose program was stopped over USB still shows up on Bluetooth, and the driver station shows READY but SPACE does nothing. Pressing RESET on the robot fixes it.

## Added on November 19: V2 adapter board

The V2 adapter board was designed in EasyEDA Standard, checked, and ordered. It plugs straight onto the XRP's header and into the MDD10A, so no cable is needed between them.

| Connector | Pins | Use |
| --- | --- | --- |
| CN1, CN2 | 5V, encoder A, GND, encoder B | Right and left motor encoders (GP15/14 and GP13/12) |
| CN3 | DIR1, PWM1, DIR2, PWM2, GND | Socket that plugs into the MDD10A (GP16-19) |
| U2 | GP15, GP14, GND, GP13, GP12 | Second header on the XRP for the encoder pins |
| CN4 LED (RGB_OUT) | GND, 5V, DATA | External LED strip; continues the XRP's own RGB light |
| CN5 AUX | GND, 3V3, GP20-23 | Spare pins, 3.3 V only |
| CN6 ANALOG | GND, 3V3, GP44, GP45 | Analog-capable pins, 3.3 V only |

- Claude built the starting board from the V1 board's EasyEDA export and the mounting bracket's STEP file; the teacher routed and labeled it.
- Checks: Claude's copper check found a 5V trace touching the RGB_OUT pad; after a re-route all 18 connections were correct with at least 0.15 mm between them. EasyEDA's design rule check: 0 errors.
- A V2 schematic was made to match the board. It is for reference only: don't use Update PCB from it.
- The 1:1 paper check was skipped on purpose; any fit problems get fixed in the 3D-printed bracket.
- When the board arrives: check the fit, assemble one, repeat the V2 wiring tests, then make V2 the default board in the code.

## Added on November 20: how students program the robot (Phase 4)

Students now write all their code in one short file, `tetrix_match.py`, with two functions: `autonomous(bot)` and `teleop(bot, pad)`. The teacher tested the whole routine on XRP-220ec: edit in the XRP website, press Run, disconnect, drive from the driver station, and a servo on port 1 moved to the edited angle when A was pressed.

- Decided: Python only (Blockly maybe later). The drive line is visible and editable: `bot.arcade(pad.left_y, pad.right_x)` (left stick forward/back, right stick turns).
- The match engine (timer, Bluetooth, safety stops, status light) moved to `tetrix_engine.py`, which students never open. The file name `tetrix_match.py` stayed the same, so the robots' power-on launchers didn't change.
- The driver station now sends the whole gamepad: both sticks, both triggers and 14 buttons, by name (`pad.a`, `pad.right_trigger`, ...). Xbox-style gamepads need no calibration. **G** shows each stick and button under its code name.
- New robot commands: `bot.servo(1-4).angle(0-180)`, `bot.tank(left, right)`, `bot.arcade(forward, turn)`, `pad.was_pressed("x")` for toggles.
- If student code crashes, the robot stops and the driver station shows **ROBOT CODE ERROR**; the details are in the website's Shell.
- Measured: Windows gets about 9 gamepad messages a second to the robot, so `teleop` runs about 9-10 times a second (this was also true before).
- Website, signed in with Google: files live in Google Drive. Run copies the file to the robot and makes it the power-on program; it still uses the robot's own engine. Whoever pressed Run last decides what the robot runs.
- There are only two robots. Both have the new files (XRP-220ec with `board="V2"`, XRP-4a615 with `board="V1"`), old files backed up, unused files removed.
- Student guide: [TETRIX Robot: Student Programming Guide](https://claude.ai/artifact/A2dUgtZ514hEMpMBeDvYwm) (copy: `document/Student_Programming_Guide.md`)
- After the signed-in website test, XRP-220ec's power-on program was pointed back to `tetrix_match.py` (A moves servo 1 to 45 degrees).
- Copies of this summary and the student guide are kept as Markdown in the project's `document` folder and overwritten when the docs change. `HANDOFF.md` was rewritten for the next session.

## Added later on November 20: field program

The field program, `laptop/field_controller.py`, runs one match for up to 3 robots from one laptop, each robot with its own gamepad, and starts them all at the same moment. The teacher ran a two-robot match with two gamepads.

- Decided: the Python driver station is good enough, so the field program is Python too. The web version is kept in Future ideas. A Chrome test page proved the browser can connect to a robot and read a gamepad.
- Setup screen: press a robot's number to put it on the field as Red, Blue or Green. Each driver presses START on a gamepad to claim the next robot; that robot blinks and the gamepad rumbles.
- Match screen: one shared countdown and one panel per robot (connection, state, updates per second, ROBOT CODE ERROR). SPACE starts every robot, R stops every robot. Gamepad START/BACK never start or stop the match.
- Bluetooth: the robot only accepts acknowledged messages, about 8 a second each. With its own sender per robot, two robots at once still got 8.4 a second each, the same as one alone. `laptop/rate_test.py` measures this without moving anything.
- XRP-4a615 drove with a dead right motor in the first match. The XRP's signals were correct and the MDD10A's test buttons turned the motor, so the fault was the adapter-board-to-MDD10A cable; reseating it fixed it. Its encoders still count 0, so its autonomous `bot.drive()` won't stop at the distance until that connection is fixed.

## Added on November 30: stock XRP robot

A stock XRP kit robot (XRP-313a5) now runs the same student code, driver station and field program. The teacher drove it with a gamepad.

- One new board type in `tetrix.py`: `TetrixBot("XRP")` drives the XRP's own motors and reads their encoders through XRPLib. The student file only changes its last line: `board="XRP"`. The TETRIX robots' code is unchanged.
- Calibrated on the floor: 1 foot = 12 inches on the ruler (a foot is 971 encoder counts; the wheels are about 5.84 cm, not 6), turns of 89.6 and 89.5 degrees, straight within about 5 degrees. The small motors needed a higher minimum power (35%) to finish turns.
- Bluetooth: 8.4 updates a second, the same as the TETRIX robots.
- Its power-on program is now `tetrix_match.py`; its own files (`XBox.py`, the XRP examples) are still on it and backed up.
- Not covered yet: if a student calls XRPLib's own `straight()` or `turn()`, R doesn't interrupt that move.

## Also on November 30: drive styles and a clearer field setup screen

Drivers can now pick how their robot drives, and the field program's setup screen explains itself.

| Drive style | Forward and back | Turning |
| --- | --- | --- |
| 1 One stick | Left stick up/down | Left stick left/right |
| 2 Two-stick arcade (the default) | Left stick up/down | Right stick left/right |
| 3 Tank | Left stick = left wheels | Right stick = right wheels |

- **Driver station:** a new **Drive** row on the Settings screen (S). The arrow keys follow the chosen style too.
- **Field program:** each driver presses **X** on their gamepad on the setup screen to cycle their own robot's style; it is shown on the robot's panel and remembered per robot.
- **Robot:** the student file's drive line is now `bot.drive_pad(pad)`, which drives in the chosen style. Students can still write their own `arcade` or `tank` line instead. The student guide explains it.
- **Field setup screen:** a "How to set up" box lists the gamepad keys for drivers (START claim, START again = next robot, BACK let go, X drive style) and the keyboard keys for the teacher. Each robot's panel shows what its driver can still do. The match screen shows only the keys that work during a match (R, I, ESC).
- **Updating robots is one command now:** plug in one robot and run `python laptop\update_robot.py`. It identifies the robot, uses its board setting, backs up its files, copies the new ones and restarts it. All three robots were updated this way.

## Also on November 30: first 3-robot match

The field program ran a real match with all three robots (XRP-220ec, XRP-4a615 and the stock XRP-313a5), each driven by its own gamepad from one laptop. It worked.

| Robot | Updates per second, alone | All three at once |
| --- | --- | --- |
| XRP-220ec | 8.2 | 7.9 |
| XRP-4a615 | 8.4 | 8.2 |
| XRP-313a5 | 8.4 | 8.2 |

- Three Bluetooth connections cost almost nothing: the worst gap between updates was 0.24 s, under the robots' 0.5 s safety stop.
- The field program connected all three robots in about 5 seconds and started them together.
- A first try of the rate test dropped one robot. The cause was the test script (it left robots silent while others connected, and robots hang up on a laptop that says nothing for 10 seconds), not the field program; the script is fixed.

Next (teacher's idea for December 1): each robot's status light shows its field color (red, blue or green) instead of orange, and switches if the robot moves to another spot.

Still to do: drive each style on a robot; fix XRP-4a615's encoder connection; copy the new laptop programs to the second laptop.

## Added on December 1: field colors, fixed spots, V2 boards arrived

In the field program each robot's status light now shows its field color, and robots are placed in fixed spots. Both were tested on XRP-313a5 and then loaded onto all three robots.

- **Field color light:** red, blue or green instead of orange: solid while waiting, flashing during the match, and the identify blink flashes the field color too. It turns orange again when the field program lets go of the robot.
- **Fixed spots:** press a robot's number to put it in the first free spot; each press moves it to the next free spot, and the press after the last free spot takes it off the field. A robot that moves keeps its gamepad and drive style, and its light changes color and blinks at once. Taking a robot off leaves its spot empty; nobody else moves. The program remembers each robot's spot.
- All three robots have the update (XRP-313a5, then XRP-220ec and XRP-4a615 later on December 1, each with `python laptop\update_robot.py`, one robot at a time on USB, with its files backed up first).

The V2 adapter boards arrived as bare boards. The silkscreen matches the design: encoder headers on IO12-15, the MDD10A socket on IO16-19, and the extra AUX, ANALOG and RGB OUT connectors.

V2 board (left) and V1 board (right):

![V2 adapter board (left) and V1 board (right)](images/v1_v2_boards.jpg)

**The V2 board works.** The teacher soldered the first one and tested it on XRP-220ec (the V2-wired robot), replacing the jumper wires: it worked. That completes Phase 3, so **V2 is now the default board** in the code (`TetrixBot()`, `run_match` and the student template's last line). The robots don't change: each one names its own board on its student file's last line (`"V2"`, `"V1"`, `"XRP"`). Optional: re-check the encoders and the 1-foot drive with the soldered board.

The V2 board's **RGB OUT** connector (CN4) is not a separate pin: it is the data out of the XRP's own RGB light, so a light plugged in there is the next one in the same chain. The teacher plans to add a single RGB light there, so the robot code now sends the status to the board's light **and one more** (`RGB_OUT_LEDS = 1`; for a strip it becomes the strip's LED count). Both lights always show the same color and pattern. It is ready in the code and goes onto the robots with the next update.

The [student guide](https://claude.ai/artifact/A2dUgtZ514hEMpMBeDvYwm) now also covers matches on the field (claim a robot with START, X for drive style, BACK to let go) and what the robot's light means, including the team colors.

## Added on December 2: extra light on RGB OUT works

The teacher wired a single RGB light to the V2 board's RGB OUT on XRP-220ec. After the robot got the new code it matches the board's own light exactly (orange, team color, flashing in a match).

- RGB OUT's 5 V comes from the XRP's battery-made "Servo Power 5V", so it only has power with the robot's power switch on.
- The light stayed dark at first; a direct test showed the wiring and LED were fine, and since then it works. If it ever flickers, the 3.3 V data signal is marginal for that LED: a diode in its 5 V wire or a level shifter fixes it.

## Added on December 8: two more stock XRPs, and a Windows app

Two more stock XRP robots now run the match program, and the field program has a new Windows version with drag and drop.

- **XRP-46d22 and XRP-e53b8** (both stock XRP kits) were updated with `board="XRP"`. Their power-on programs were XRP examples, so the updater got a new option (`--set-launcher`) that switches the power-on program to the match program. XRP-e53b8 runs the newest XRP software (MicroPython 1.29) and passed a Bluetooth check. Neither has been driven yet.
- **Using another laptop:** install Python 3.13 and the four packages, copy the project folder (a local, non-synced folder is safest), and run the same programs.

**TETRIX Field, the Windows app.** The field program rebuilt as a real Windows app with the teacher's design: a classic menu bar, then three columns: the Field (Red, Blue, Green), the Robots that are on, and the Controllers (Xbox pads and the keyboard).

- Robots and controllers are **dragged** onto a spot, each on its own and in any order. Dropping onto a taken slot swaps the two; dragging one back to its list takes it off the field. Nothing can move during a match.
- The **drive style is picked with the mouse** for each spot, so drivers can't change it by accident.
- Menus hold the autonomous settings, saved field layouts, robot nicknames and a controller test. A big banner shows READY, the autonomous countdown, PICK UP CONTROLLERS and driver control.
- Xbox controllers now go through Windows' own controller system: no calibration, they work even when the window isn't selected, and double-clicking one makes it rumble.
- **Portable:** one 114 MB folder with `TETRIX Field.exe`; copy it to any laptop, no Python needed. A demo launcher shows it with pretend robots and controllers.
- Tested in demo mode and as a copied portable folder. Next: real controllers and robots. The Python programs stay as the backup.

Setting up the field:

![TETRIX Field: setting up the field](images/field_app_setup.png)

Autonomous countdown during a match:

![TETRIX Field: autonomous countdown](images/field_app_autonomous.png)

Driver control:

![TETRIX Field: driver control](images/field_app_driver_control.png)

## Added on December 9: more TETRIX Field features

The teacher ran the app (it works) and asked for more. All of these are built and tested in demo mode, and the portable app was rebuilt.

- **Blink one robot:** a Blink button in each field box, plus Robots > Blink one robot.
- **Pause one robot:** a Pause button under Blink holds just that robot still (it gets a centered controller with nothing pressed) while the others keep driving. It stays connected and in the match; Resume gives control back. During autonomous the robot runs its own program, so a pause takes hold when driver control starts.
- **Live controller pictures:** every controller card shows a simple line drawing of a controller that lights up as buttons are pressed and sticks are moved, so it's easy to see which controller is which. Live only between matches. The Keyboard card shows the arrow keys.
- **New Controller test window** (View > Controller test): a panel per controller with a tile for every button, stick and trigger, labeled with the names the robot code uses (`pad.a`, `pad.left_y`...), two stick circles and a large picture.
- **Connection health:** 4 bars on each connected robot's card, from how many controller updates reach the robot each second and how long since it last answered. Windows can't report signal strength once a robot is connected, so this measures what matters: whether commands get through.
- **Battery gauge:** each robot's card shows its battery voltage, or "switch off" when the power switch is off. The robot side is written but not on the robots yet: the reading still has to be checked against a meter on a real robot.
- The controller here is an Xbox one. PS4 controllers aren't seen by the app (Windows' Xbox controller system only), so they'd need extra software or a change to the app.

Connection bars and battery gauges (demo robots; Green shows a weak link and a switched-off robot):

![TETRIX Field: connection bars and battery gauges](images/field_app_meters.png)

The Controller test window:

![TETRIX Field: Controller test window](images/field_app_controller_test.png)

**Checked at school the same day:** every robot now reports its power. The TETRIX robots' XRPs are fed by step-down converters, so the reading is the converter's output (XRP-220ec 9.5 V; XRP-4a615 5.3 V from a 5 V converter), not the 12 V battery. The gauge shows it as **power** against each robot's normal level: yellow 5% below, red 8% below. The stock XRPs read their real AA battery (5.4 to 6.1 V). A true 12 V battery reading is saved as an idea for a V3 board (a voltage divider into a spare input).

## Added on December 9 (afternoon): diagnostics and robot info

Two more teacher requests: a Diagnostics menu for robots plugged in by USB, and robot details that travel with the robot.

**Diagnostics > USB robot check.** Plug a robot in, pick it, and click Check. The report shows:

- which XRP it is (including the first-generation ones), its MicroPython and XRPLib versions, and its power reading
- whether the TETRIX files are on it, and the robot's own info file
- which program runs when it is switched on, with a **Make TETRIX the start-up program** button (the old launcher is backed up first) and a **Restart robot** button

The first-generation XRPs (Beta boards, which plug in by micro-USB) show up as a different kind of USB device, which is why the updater couldn't find them. The updater now finds them but stops before changing anything, as the teacher asked. One was checked (XRP-3862e, which runs a class lab program at power-on) and left unchanged.

![TETRIX Field: Diagnostics, USB robot check](images/field_app_usb_check.png)

**Robot info on the robot.** Each robot now keeps a small file, `robot.json`, with its **board** (V1, V2 or stock XRP), its **nickname** and, for TETRIX robots, its **normal power**. So:

- every robot runs the same student file; its last line is just `run_match(autonomous, teleop)`, and the robot reads its board from its own file
- the details go with the robot to any field laptop or driver station: when a laptop connects, the robot sends them over Bluetooth in a few seconds, while its card says **Connected - reading robot info...**
- a robot without the file shows **No robot info yet: right-click > Robot info** in orange; the **Robot info** window sets the nickname, board and normal power and saves them on the robot (renaming a robot also saves the name on it)
- robots with older code keep working, without the info

![TETRIX Field: a robot with no robot info yet (Blue)](images/field_app_robot_info_card.png)

![The Robot info window](images/field_app_robot_info_dialog.png)

All five robots were updated and checked over Bluetooth: XRP-220ec (V2, DemoBot1, 9.5 V), XRP-4a615 (V1, BemoBot2, 5.3 V), XRP-313a5 (stock, Stocky1), XRP-46d22 and XRP-e53b8 (stock, no nicknames yet). One problem was found and fixed on a real robot: lines the robot sent the instant Bluetooth connected were lost, so it now waits for the laptop's first message. Every robot was backed up before the update.

**The USB check left a robot stopped.** The red robot kept losing its Bluetooth connection: the field app could connect, but nothing came back. The USB check stops the robot's program while it looks, and when the check failed (a bug in the first version) it never restarted the robot. The XRP's own Bluetooth still accepted the connection, with nothing behind it to answer. Now the check always restarts the robot afterwards, and a robot that never answers shows **Connected, but the robot isn't answering: restart it**.

**Power input is now its own setting.** The teacher pointed out that the power input doesn't depend on the board: any board can run from **4 AA batteries**, a **5 V converter** or a **9 V converter** (both converters fed from the 12 V TETRIX battery). The Robot info window now has a separate **Power input** choice. The board now only describes the motor wiring (V2 adapter, V1 adapter, or no adapter with stock XRP motors). The power gauge follows the power input: a battery level for AA batteries, or power against the normal level for a converter.

![The Robot info window with the Power input choice](images/field_app_robot_info_power.png)

All five robots got this update and their power inputs, and three were given colour names:

| Robot | Nickname | Board | Power input |
| --- | --- | --- | --- |
| XRP-46d22 | Red XRP | no adapter (stock motors) | 4 AA batteries |
| XRP-313a5 | Green XRP | no adapter (stock motors) | 4 AA batteries |
| XRP-e53b8 | Blue XRP | no adapter (stock motors) | 4 AA batteries |
| XRP-220ec | DemoBot 1 | V2 | 9 V converter (normal 9.5 V) |
| XRP-4a615 | DemoBot 2 | V1 | 5 V converter (normal 5.3 V) |

Still to try: choosing the power input from the app's own Robot info window on a real robot (it was set on each robot over Bluetooth the way the app does it, and tested in the app's demo mode).

## Later on December 9: a field-shaped layout, and nicknames before connecting

Two more teacher requests after testing the app.

**The field across the top.** TETRIX Field now looks like the field: Red, Blue and Green side by side across the top, as in the earlier Python program, with the Robots and Controllers lists side by side underneath. Each spot box reads from top to bottom: robot, Blink and Pause, controller, drive style. Dragging works as before. It fits a 1280 x 720 laptop screen; the lists scroll when they fill up.

![TETRIX Field with the field across the top](images/field_app_horizontal.png)

**Nicknames before connecting.** Robots in the list that weren't on the field showed only their Bluetooth names, because a robot only sent its info after the app connected to it. Now each robot with a nickname adds it to its Bluetooth "I'm here" signal, which every laptop hears before connecting, so the Robots list shows the nickname on any laptop. A robot without a nickname advertises exactly as before (the teacher's rule), and a rename shows in the signal at once.

All five robots were updated and checked from the laptop over the air: Red XRP, Green XRP, Blue XRP, DemoBot 1 and DemoBot 2 all announce their nicknames.

**More motors: an idea for a V3 board.** Each robot drives two motors today, its drive motors. A TETRIX robot's MDD10A driver has exactly two channels, and the stock XRPs use their Motor L and Motor R ports (the XRP's Motor 3 and Motor 4 ports aren't in the student commands yet). Cytron makes no four-motor version of the MDD10A at 10 A per motor; its four-motor board handles only about 1.5 A each. The teacher prefers adding motors over **I2C** through the XRP's Qwiic connector, which needs no extra XRP pins. No ready-made I2C motor driver handles 10 A, so the likely V3 design is a small I2C chip (such as a PCA9685) driving more MDD10As. That joins the real 12 V battery gauge on the list of V3 board ideas. Nothing is ordered or built.

## End of December 9: practice mode, and a plan for students

The teacher asked for a program for one student and one robot, where students can test their autonomous and, later, build it from blocks instead of typing code.

**Practice mode (built).** It is part of TETRIX Field rather than a separate program, so both share everything already built. A drop-down above the match buttons switches between **Field mode** (up to 3 robots) and **Practice mode** (one robot), and each laptop remembers its choice. Practice mode shows one **YOUR ROBOT** spot and three buttons:

- **Test autonomous** runs only the robot's autonomous, with the controller ignored, and stops by itself when the autonomous ends.
- **Drive** goes straight to driver control.
- **Full match** runs autonomous, then driver control, like a real match.

![TETRIX Field in Practice mode, testing a robot's autonomous](images/field_app_practice.png)

No robot changes were needed. It was tested in the app's demo mode; trying it on a real robot is next, with the wheels up first.

**The plan from here, one step at a time:** a block editor (Blockly, the same style as Scratch) where students snap together moves like *drive forward 24 inches* and *turn right 90 degrees*, with the Python it makes shown alongside; then sending that program to the robot by **USB cable only**, as its own file so it never replaces a student's written code. The robot's info will record which autonomous to run (written code or blocks), choosable in the Robot info window.

**Security, still to decide.** Right now any laptop or phone can connect to any robot that is switched on and free; only one connection at a time keeps a robot in use safe. The proposal is a PIN for each robot, checked without ever sending the PIN over the air. The teacher's direction is two programs built from the same code: a **student program** that needs the robot's PIN (the teacher gives it or types it in), and the **teacher's field program**, which needs no PIN and can show and change robot PINs. The teacher is talking this over with fellow teachers before anything is built. It will come before blocks can be sent to a robot.

Still to do: copy the new `pc_controller.py` to the second laptop (the old one still drives, but sends no buttons).

## Hardware findings

The drive motors don't use any of the XRP's built-in motor ports, and there is room for about four more TETRIX motors. These pin assignments were read from the robot's firmware.

| Pins / port | Used for | Status |
| --- | --- | --- |
| GP16-19 (Expansion header) | MDD10A: PWM at 20 kHz (GP16, GP18) and direction (GP17, GP19), 3.3 V logic | Drive motors |
| GP20-23 (Expansion header) | Drive encoders | Also wired to the board's Motor 3 port. Leave Motor 3 empty. |
| Motor L, Motor R, Motor 4 ports | Built-in driver, small XRP motors only | Free |
| Servo ports S1-S4 (GPIO 6, 9, 7, 8) | Standard servo pulses | Free |
| Encoder inputs on Motor L, R, 4 | Encoders for added motors | Free |

- **Free pins:** SparkFun's pinout confirms the only header pins with nothing else attached are GP12-19. GP16-19 drive the MDD10A; **GP12-15 are the V2 encoder pins.**
- **GP26-29 run the Bluetooth/Wi-Fi radio** and must never be used. An earlier suggestion (and Gemini) listed them as free; that was wrong.
- **Power:** the XRP's barrel jack takes 4.8-11 V. Of the two converters being tested, the 12 V to 9 V one is recommended; 5 V is barely above the minimum and can brown out.
- The built-in motor ports output switched battery power, not a logic signal, so they can't drive the MDD10A directly.
- **Adding motors later (Phase 6):** a servo-pulse motor controller (for example a REV SPARK Mini) on each servo port, powered from the 12 V battery. Check the TETRIX encoder voltage before adding encoders.

## Files changed and next steps

| File | What changed |
| --- | --- |
| `robot/tetrix_match.py` | Repeating matches, stop/restart, autonomous length from the laptop, status light, USER button, hidden-robot fixes, `BOARD` setting |
| `robot/tetrix.py` | `TetrixBot("V1"/"V2")` board selection, `bot.wait()`, early stop of autonomous |
| `robot/encoder_test.py` | New: turn the wheels by hand to check encoder counts (for the V2 test) |
| `laptop/pc_controller.py` | Match screens, robot list, Gamepad screen, Settings screen, N/I/R/S keys, goodbye message |
| `laptop/robots.json`, `gamepad_settings.json`, `match_settings.json` | Saved nicknames, gamepad calibrations (per layout), autonomous settings |
| `DEVELOPMENT_PLAN.md`, `README.md`, `HANDOFF.md` | Plan of record, teacher instructions, technical notes |
| `reference/ (V2 board files)` | V2 PCB and schematic exports, the scripts that built them, and the layout notes with pins and checks |
| `robot/tetrix_engine.py` | New Nov 20: the match engine moved out of tetrix_match.py, which is now the short student file (autonomous and teleop). tetrix.py gained servos, arcade and tank |
| `laptop/field_controller.py` | New Nov 20: the field program, up to 3 robots on one laptop (field_settings.json remembers the last field); rate_test.py measures Bluetooth updates per robot |
| `robot/tetrix.py (Nov 30)` | New board type "XRP" for stock XRP kit robots, calibrated on XRP-313a5 |
| `laptop/update_robot.py` | New Nov 30: updates one robot on USB (backup, copy with its board setting, restart). Nov 30 also added drive styles (MODE message, bot.drive_pad) and the field setup screen's How-to box |

Still to do:

- [x] Set up the second laptop (Python 3.13, `bleak`, `pygame-ce`, the `laptop` folder).
- [x] Two-laptop tests: each laptop took a different robot, both ran at once, robots swapped between laptops.
- [x] V2 wiring on one robot: encoders, drive, turn, full match.
- [x] V2 robot: 1 foot forward and 1 foot back, encoders count down going backward, ruler shows about 1 foot each way.
- [ ] Check the status light colors and the USER button by eye.
- [ ] Drive both robots on the floor; nickname and label them.
- [ ] Copy the new pc_controller.py to the second laptop (both robots already have the Phase 4 files).
- [ ] Phase 3: when the V2 board arrives, check its fit on the bracket, assemble it, and repeat the V2 wiring tests.

## December 10: Macs, Chromebooks, GitHub and a new name

**Students don't all use Windows.** Many have Macs and some have Chromebooks. The Windows program could be made to run on a Mac with real work, but Chromebooks can't run it at all. What works on all three is a **web app in Chrome**: Chrome can talk to Bluetooth devices, read game controllers and use USB cables. The XRP's own web coding tool already works this way, and the robots need no change. So the plan is now: the teacher's field program stays on Windows, and the **student program becomes a Chrome web app**. The first step is a small test page to try on a student Mac and a school Chromebook, to find out early whether school settings block Chrome's Bluetooth.

**Security, decided for now.** No protection against using someone else's robot while we're still developing, because it would get in the way. Later, the rule will be that pairing a laptop with a robot needs a **USB cable** once; after that the laptop connects over Bluetooth by proving it holds the key they swapped. Programming a robot stays cable-only.

**The project is on GitHub.** Everything (robot code, the Windows app's code, the laptop tools and these documents) is now stored at **github.com/mulscully/tetrix-xrp**, as a public project under the MIT licence, so other schools with XRPs could use it. Every change is recorded and can be undone. Builds, each laptop's settings, robot backups and any future PINs or keys are kept out. The student web page will be hosted from the same place with GitHub Pages, free.

**A new name: MPRobotics GameField.** TETRIX is Pitsco's trademark. Saying a project *works with* TETRIX is fine, but using it as part of the program's own name is weaker, so the Windows app is now **MPRobotics GameField**. The README also says the project isn't affiliated with Pitsco or SparkFun. The app was rebuilt under the new name with its settings carried over.

## The student web page: first version

The test page for students is live at **mulscully.github.io/tetrix-xrp**. It opens in Chrome or Edge on Windows, Mac or Chromebook, with nothing to install. On the first try in Chrome it **connected to a real robot, drove it, and ran its autonomous**.

![The student web page during a practice match, with the controller test open](images/web_practice_page.jpg)

What a student can do on it:

- **Connect** by picking the robot from Chrome's own list. The page then shows the robot's nickname, board, power and connection bars.
- **Test autonomous**, **Drive** or **Full match**, with **Stop** (or the Space bar) at any time. Test autonomous ignores the controller and stops by itself at the end.
- Drive with an Xbox controller, or the arrow keys.
- **Robot info:** change the robot's nickname, board and power settings, saved on the robot itself, so every laptop sees the change.
- **Controller test** (folded away until opened): a tile for every button and stick, named the way robot code uses it (`pad.a`, `pad.left_y`), with stick circles and a controller picture that lights up.

The page speaks exactly the same messages as the Windows program, so the robots needed no change. Every change to the page is published automatically from GitHub within about a minute.

**Still to try:** saving robot info to a real robot, and opening the page on a **student Mac** and a **school-managed Chromebook**, where school settings might block Chrome's Bluetooth.

## Servos on controller buttons

The student page has a new section, **Controls: servos on buttons**, so students can make a servo answer the controller without writing code first.

- **A card for each of the 4 servos:** a name, a start angle and limits, plus a **Try it** slider that moves the real servo over Bluetooth while the robot is stopped, so students can find their angles.
- **A row for each button:** **Go to** an angle, **Toggle between** two angles, **Hold** (one angle while held, another when let go), or **Nudge** (moves a little while held). Clicking a button on the controller picture adds it, and the picture colors each button by its servo.
- **Continuous servos:** a **Continuous** check box turns the card into speeds: a stop point, **Spin while held**, **Toggle spin**, or **Stick sets speed**.

**The page writes real Python.** Following the teacher's decision, the controls are not hidden settings: the page writes them as short, readable Python at the end of `teleop()` in the robot's `tetrix_match.py`, for example `claw.toggle(40, 110)` or `intake.spin(80)`. Students can read it, change it, and add to it. **Read from robot** loads the controls back onto the page.

**Sending needs the USB cable**, as agreed for programming. Before replacing anything, the page checks the new file for Python errors on the robot and keeps the old file as a backup. It also warns if a student has hand-edited the controls code, or if other code moves the same servo.

**Tested:** the **Try it** slider moved a real servo on Red XRP. It first failed because the robot's power switch was off: the USB cable alone doesn't power the servo ports. The generated code was also tested against the robot library on the laptop.

**The robot update tool now keeps students' work.** It used to replace each robot's `tetrix_match.py`. It now keeps the robot's own file, and only installs the blank one when asked.

**Still to try:** sending controls to a robot and driving with them, and a real continuous servo. Only Red XRP has the new robot code so far. Next for accessories: the XRP's Motor 3 and 4 ports, and later extra TETRIX motors.

## Version numbers, aux motors and a code view

**Version numbers.** The robot code, the student page and MPRobotics GameField now share one version number. It started at **0.9.0** on December 10; **1.0.0** will be the first classroom use. Each robot reports its version over Bluetooth, and the page and GameField say when a robot needs updating. Every version is tagged on GitHub, with a Release holding the Windows app as a download, and a plain-English **CHANGELOG** for teachers.

**The GitHub page is filled in:** a description, the student page as its website, topics, and a new README front page with a quick start for teachers and students.

**Version 0.10.0** (the same afternoon) added:

- **Tabs** in the Controls section, **Servos** and **Aux motors**, so it stays short as parts are added. One controller picture and one Send button cover both. A button already in use asks before it gets a second job.
- **Aux motors:** the XRP's Motor 3 and Motor 4 ports, with Run while held, Toggle run, or Stick sets speed, and hold-to-run **Try it** buttons. Motor 3 can't be used on V1 boards, whose pins carry the drive encoders.
- **Safer stops:** every safety stop now also stops Motor 3/4 and continuous servos. That covers the end of autonomous, a lost laptop, a code crash, and the end of a match.
- **Code view:** the robot's whole student file, read-only, with line numbers and colors. The page-written controls show in blue, with a preview of what a send would write. Editing there may come later.
- **A version check before sending:** the page won't send controls to a robot too old to run them.

**Sensors** (line sensor, range finder) are not decided yet. TETRIX robots can carry the same sensors as the XRP kit. The ideas so far: live readings on the page, controller rumble, "only if" safety conditions, and driver assists such as follow the line while a button is held.

**Still to do:** update every robot to 0.10.0 (planned for the afternoon of December 10, all except the first-generation XRP), then try sending controls, a continuous servo and a real Motor 3/4.

## Tidying the GitHub page

- **Only the current system is on GitHub.** The front page now covers the student page, the Windows app (MPRobotics GameField) and the robots, with a new Windows section: installing, demo mode, field and practice mode, the status light, and troubleshooting.
- **The old Python programs** (the first driver station and field program) were removed from GitHub but **kept on the teacher's laptop** as a backup.
- **The adapter board photo and V1/V2 notes stayed**, since they apply to the Windows version too. They're updated so the board is chosen in Robot info.
- **Board files for others to order boards** will go in a `hardware/` folder: the Gerber zip a board maker needs, a parts list, the schematic, the bracket, and an ordering guide.

**To do (teacher):** export the V2 Gerber files from EasyEDA (Fabrication > PCB Fabrication File (Gerber)), so the hardware folder can be built.

## All five robots updated to 0.10.0

On the afternoon of December 10, all five robots were updated by USB, one at a time, in about five minutes: Red XRP, Green XRP, Blue XRP, DemoBot 1 (V2 board) and DemoBot 2 (V1 board). Each one reported "TETRIX robot software 0.10.0" when it restarted. Every robot kept its own settings and its own student file, and its old files were backed up on the laptop first. The first-generation XRP was left alone, as agreed.

DemoBot 2 has a V1 board, so it can't use Motor 3; Motor 4 works.

**Still to do:** copy the new MPRobotics GameField to the other laptops (or download it from the 0.10.0 release on GitHub), then try sending controls by USB and driving with them, a continuous servo, and a real motor on Motor 3 or 4.

## December 15-18: V3 board, a case, and a GameField fix

**V3 adapter board** (its own session). The agreed changes from V2:
- the 12 V battery wires straight into the board, with screw terminals feeding the MDD10A and the 9 V converter, replacing the hand-made splitter
- a mini blade fuse and a 12 V power light
- a real 12 V battery gauge, read on XRP pin GP45
- no I2C connector: the XRP's own Qwiic socket is used instead

It is laid out and routed in EasyEDA. Before ordering: final edits and silkscreen, then export the order files (Gerber zip, BOM, Pick and Place) into `reference\V3_order`.

**Electronics case** (its own session). Requirements only so far: a 3D-printed cover that fastens to the existing printed bracket, over the XRP, the V3 board, the MDD10A and the converter.

**GameField fix.** The controller pictures in MPRobotics GameField used to grey out and freeze while a match ran. They now keep lighting up during a match, showing what each driver is pressing. The app is rebuilt and its self-test passed; the teacher confirmed it with a real controller, and it will go into the next release.

**Web page fix.** On the student page, the controller picture in the Controls section barely reacted to the controller, so it looked as if the page wasn't seeing it when no robot was connected. Now pressed buttons and triggers get a bright orange ring and the stick tops move with the sticks, with or without a robot. It is published; the teacher confirmed it works with a real controller. (Chrome only shows a controller to a page after a button on it is pressed.)

**On GitHub:** the V3 board files and the case notes are now in the repository's `reference` folder.

**Version 0.10.1 released (December 18).** A bug-fix release with both controller picture fixes. The Windows app is a download on GitHub (release 0.10.1), and the student page shows the new version. The robot code didn't change, so the robots stay on 0.10.0 and need no update. Still to do: put the new app on the other laptops.
