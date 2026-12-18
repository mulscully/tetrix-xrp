# Changelog

What changed in each version, for teachers. Version numbers are MAJOR.MINOR.FIX:
FIX = bug fixes only, MINOR = new features, MAJOR = every robot must be updated or students' code changes.
The robot code, the student web page and MPRobotics GameField share one version number.
Each robot reports its version over Bluetooth; the web page and GameField show it and say when a robot needs updating.

## 0.10.1 (2026-12-18): controller picture fixes

Bug fixes only. **Robots don't need updating:** robots on 0.10.0 work fully with 0.10.1.

**Student web page**
- The controller picture in the Controls section now shows the controller live: pressed buttons and triggers get an orange ring, and the stick tops move. (Before, presses showed only as a thin dark outline and the sticks never moved.)

**MPRobotics GameField**
- The controller pictures now keep lighting up during a match (before, they greyed out and froze while a match ran).

## 0.10.0 (2026-12-10): aux motors, tabs and code view

**Student web page**
- The Controls section has tabs: **Servos** and **Aux motors**. One controller picture and one Send button for both; a button already used by another part asks before it is used again.
- **Aux motors:** the XRP's Motor 3 and Motor 4 ports. Run while held, toggle run, or a stick sets the speed. **Try it** buttons run the motor while held.
- **Code view:** the robot's whole `tetrix_match.py`, read-only, with line numbers and colors. The CONTROLS lines show in blue, and "Show it with this page's controls" previews the file before sending.
- Before sending, the page checks the robot's software version and stops if the robot is too old for the controls.

**Robots**
- `bot.motor(3)` / `bot.motor(4)`: `run`, `stop`, `toggle_run`, `run_with`, `position`. Motor 3 is refused on V1 boards (its pins carry the drive encoders).
- Safety stops (end of autonomous, lost laptop, code crash, end of match) now also stop Motor 3/4 and continuous servos.

## 0.9.0 (2026-12-10): first numbered version

Everything built so far, from the first Bluetooth test in November 2026:

**Robots (TETRIX MAX on an XRP controller, and stock XRP kit robots)**
- One student file, `tetrix_match.py`, with `autonomous(bot)` and `teleop(bot, pad)`; a match engine handles timing, Bluetooth and safety stops.
- Adapter boards V1 and V2, and stock XRP robots, chosen per robot in its `robot.json`.
- Status light (orange, team colors on the field, blue identify blink), battery/power report, robot info (nickname, board, power input).
- Servos: `angle`, `toggle`, `nudge`, `limits`, `start`, and continuous servos with `spin`, `stop`, `toggle_spin`, `spin_with`.
- Controller: `pad.was_pressed` and `pad.was_released` for buttons and triggers.
- The robot reports its software version.

**MPRobotics GameField (Windows field program)**
- Up to 3 robots on the Red, Blue and Green spots, drag and drop, one shared match clock.
- Practice mode for one robot: Test autonomous, Drive, Full match.
- Robot info editor, controller test, USB robot check, autonomous settings, saved layouts.

**Student web page** (https://mulscully.github.io/tetrix-xrp/, Chrome or Edge on Windows, Mac, Chromebook)
- Connect to one robot over Bluetooth: Test autonomous, Drive, Full match, Stop.
- Robot info editor and controller test.
- Controls: servos on buttons (position or continuous), written as Python into `teleop()` and sent by USB cable.
- Warns when a robot has older software.

**Laptop tools**
- `laptop/update_robot.py` updates a robot over USB; it now keeps the robot's own `tetrix_match.py` (add `--new-student-file` to replace it).
