# Development plan: TETRIX XRP robots

Agreed 2026-11-18. One phase at a time; a phase starts only when the one before it is done.
Check items off here as they are finished. `HANDOFF.md` has the technical details.

| Phase | Goal | Status |
| --- | --- | --- |
| 1 | Two robots on two laptops | **Core tests passed** (2026-11-18); a few checks left |
| 2 | Prove the V2 GPIO wiring on one robot | **Done** (2026-11-19) |
| 3 | Finish the V2 adapter board in EasyEDA | **Works** 2026-12-01: first board soldered and tested on XRP-220ec |
| 4 | How students program the robot (autonomous + joystick-controlled mechanisms) | **Done** 2026-11-20 (second laptop still needs the new `pc_controller.py`) |
| 5 | Field program (Python): 3 robots, 3 controllers, 1 laptop | **Working** 2026-11-30 (3-robot match with 3 gamepads) |
| 6 | Extra motors (servo-port motor controllers) | Later |

## Phase 1: Two robots on two laptops

Goal: two drivers on two laptops drive two robots at the same time, and robots can move between laptops without restarting anything.

Robots
- [x] XRP-220ec has the current files (`tetrix.py`, `tetrix_match.py`, BOARD "V1")
- [x] XRP-4a615 has the current files and boots into `tetrix_match.py`
- [ ] Nickname both robots on the Choose a robot screen (E) and label them physically
- [x] Match settings on the laptop (S): autonomous on/off and length. Tested on XRP-4a615 (2026-11-18)
- [x] Latest `tetrix.py` + `tetrix_match.py` on both robots (XRP-220ec updated 2026-11-18)

Second laptop
- [x] Install Python 3.13 and run `pip install bleak pygame-ce`
- [x] Copy the whole `laptop` folder, including `robots.json`, `gamepad_settings.json` and `match_settings.json`
- [x] Bluetooth on; start with `python pc_controller.py` (2026-11-18)

Tests (wheels off the ground first)
- [x] One laptop drives both robots, switching between them with N, no robot restarts (2026-11-18)
- [x] Each laptop connects to a different robot (2026-11-18)
- [x] Both laptops run both robots at the same time (2026-11-18)
- [ ] Status light by eye: blip with no laptop, solid when connected, flashing in a match, blue on connect and on I
- [x] Swap: robots switched between the two laptops (2026-11-18)
- [ ] Close a driver station: the robot reappears on the other laptop within a few seconds
- [ ] USER button on a robot: drops its laptop, reappears, blinks blue
- [ ] Drive on the floor with both robots

Done when: all tests pass. Anything that fails gets fixed before Phase 2.

## Phase 2: Prove the V2 GPIO wiring

Goal: one robot jumper-wired to the V2 pins drives exactly like a V1 robot.

| Signal | V1 pin | V2 pin |
| --- | --- | --- |
| MDD10A PWM1 / DIR1 | IO16 / IO17 | IO16 / IO17 (same) |
| MDD10A PWM2 / DIR2 | IO18 / IO19 | IO18 / IO19 (same) |
| Left encoder A / B | IO20 / IO21 | **IO12 / IO13** |
| Right encoder A / B | IO22 / IO23 | **IO14 / IO15** |

- [x] Test robot: XRP-220ec, rewired 2026-11-19 (old files in `backup/robot-XRP-220ec-2026-11-19-before-V2/`)
- [x] Copy `tetrix.py`, `encoder_test.py` (BOARD "V2") and `tetrix_match.py` with `BOARD = "V2"`
- [x] Encoder test: both sides count, independently (the robot's power switch must be ON; on USB power alone the encoders get no supply)
- [x] Drives backward with the joystick (teacher, 2026-11-19); teleop doesn't use the encoders, so this checks the motors only
- [x] `drive(-1.0)`: reached, left -341 / right -309 counts, so the encoders count down (2026-11-19). Forward in the same run: left 342 / right 348
- [x] `drive(1.0)`: reached, left 342 / right 346 counts (target 353, stops within 15). `turn_gyro(90)`: reached, gyro 90.6 degrees (2026-11-19)
- [x] Ruler check: about 1 foot forward and 1 foot back (teacher, 2026-11-19)
- [x] Full match from the driver station (teacher, 2026-11-19)

Done when: the V2 robot passes every test. V2 stays non-default until Phase 3 is finished.

## Phase 3: V2 adapter board in EasyEDA

Goal: an adapter board that plugs straight into the XRP header and the MDD10A, wired to the proven V2 pins.

Inputs needed in the project folder
- [ ] EasyEDA export of the current board (File > Export > EasyEDA source); say whether it is EasyEDA Standard or Pro
- [ ] STEP file of the 3D-printed mount

Design
- [x] Bracket STEP read; XRP and MDD10A positions, XRP pin positions from SparkFun's KiCad file (see `reference/V2_board_layout_notes.md`)
- [x] MDD10A input: 2.54 mm shrouded header; a plain 1x5 female socket fits in it, so the V2 board plugs straight onto it (2026-11-19)
- [x] MDD10A connector position measured (centered on its edge, pins 2.54 mm in) and heights (XRP header 8.52 mm, MDD10A shroud 11.5 mm, socket flush): standard headers, board level (2026-11-19)
- [x] Read the current board's connections from the export (V1 = "XRP Interface Board V0.9a")
- [x] V2 PCB built from V1 (Claude), extra connectors added (LED (RGB_OUT), AUX GP20-23, ANALOG GP44/45), routed and labeled
  by the teacher; copper check PASS after a 5V re-route (2026-11-19). Details: `reference/V2_board_layout_notes.md`
- [x] Version label: board relabeled "V2" to match the code (2026-11-19)
- [x] EasyEDA DRC: 0 errors (2026-11-19)
- [x] V2 schematic made from the routed board's nets (Claude, `reference/make_v2_sch.py`), matches the PCB (2026-11-19)
- [x] Board ordered (2026-11-19). 1:1 paper check skipped by choice: small fit differences get fixed in the 3D-printed bracket
- [ ] The V2 board spans **both** 2x20 headers: GP16-19 (MDD10A) are on one, GP12-15 (encoders) on the other (Pico-style inner rows; confirm on the silkscreen). Take the header spacing from SparkFun's XRP board files and check with a ruler. Staying on one header isn't practical (IO20-23 = Motor 3, GPIO26-29 = radio, IO40-43 would need solder jumpers cut on every XRP)
- [ ] Measure the mount from the STEP file; take header positions from SparkFun's XRP files and Cytron's MDD10A drawing; check the MDD10A with a ruler
- [ ] Decide the status-light pin: IO0 (distance sensor) or IO44 (line follower)
- [ ] Decide whether to add a NeoPixel connector with a 74AHCT125 level shifter and a 470-1000 uF capacitor
- [x] Bluetooth disconnect button: decided 2026-11-18 to use the XRP's own USER button (already in the code), no extra button on the board. Keep it reachable when the board and mount are designed; if the mount covers it, a button from header pin 36 to GND does the same job
- [ ] Decide whether to add a RESET button: from the header's RUN pin to GND (check the header labels for RUN first). Restarts the robot when its program isn't running; keep it clearly apart from the Bluetooth button
- [x] Update the schematic (encoders to IO12-15), then the PCB; run DRC (2026-11-19)
- [ ] Print the layout 1:1 on paper and lay it over the real boards
- [x] Order one board (2026-11-19)
- [x] Boards arrived 2026-12-01 (bare, unassembled; photo with a V1 board: `document/images/v1_v2_boards.jpg`)
- [x] Assembled one V2 board and tested it on XRP-220ec (the V2-wired robot) in place of the jumper wiring: teacher, 2026-12-01: "it worked"
- [ ] Optional encoder/distance re-check with the soldered board (`robot/encoder_test.py`, `drive(1.0)`, `turn_gyro(90)`), if not already part of the teacher's test
- [x] (2026-12-01) Made "V2" the default board in `tetrix.py` / `run_match` and the student template's last line; `update_robot.py` now swaps whatever board that line names (all robots already name their board on the student file's last line, so nothing changes for them)

Done when: an assembled V2 board passes the Phase 2 tests. Then make "V2" the default in `tetrix.py` and set `BOARD = "V1"` on the V1 robots.

## Phase 4: How students program the robot

Goal: students write their robot's autonomous and teleop code in one file, in the XRP website (xrpcode.wpi.edu), and can put servos and mechanisms on any stick or button.

Proposed design (to be decided at the start of this phase)
- Students edit one file with `autonomous(bot)` and `teleop(bot, pad)` (like FRC), ending with `run_match(autonomous, teleop, board="V2")`. Pressing Run in the website also makes it the power-on program.
- The match engine (timer, countdown, watchdog, status light, Bluetooth) moves into a library file students never edit.
- The laptop sends the whole controller (all sticks, triggers, buttons) with standard names, using SDL's built-in controller mapping instead of raw axis numbers. `pad.left_y`, `pad.a`, `pad.right_trigger`, ...
- `teleop` is called each time a gamepad message arrives (about 9 a second: each acknowledged Bluetooth write takes ~115 ms on Windows, measured 2026-11-20) only while the laptop is connected and sending; the engine stops the motors if it isn't.
- `bot.arcade(...)` / `bot.tank(...)` drive helpers; `bot.servo(n).angle(deg)` for the XRP servo ports S1-S4. Phase 6 motors later use the same style.

Decisions
- [x] Python only (teacher, 2026-11-20). Blockly maybe later.
- [x] Drive code is visible and editable: the template's `teleop` starts with `bot.arcade(pad.left_y, pad.right_x)`; students may keep it, change it, or switch to tank drive, then add mechanisms below it (teacher, 2026-11-20)
- [x] Workflow (tested 2026-11-20, signed out): edit/Run in the website over USB, disconnect the website, then connect the driver station; check how the website stores files (`/` vs `/gusers/<name>/`)

Build and test
- [x] Laptop sends the full controller state; robot parses it into `pad` (2026-11-20, tested in simulation). Standard gamepads via SDL's mapping, no calibration; 18-byte `P` line; old `DRIVE` still accepted by the robot
- [x] Split into `tetrix_engine.py` (never edited) + student `tetrix_match.py` (same name, so launchers still point at it) (2026-11-20). Student-code crash -> robot stops, `ERR,AUTO|TELEOP` -> driver station shows ROBOT CODE ERROR
- [x] Servo support in `tetrix.py`: `bot.servo(n).angle(deg)`, `.off()`; plus `bot.arcade()`, `bot.tank()` (2026-11-20, simulation only)
- [x] XRP-220ec (V2) has the three new files (2026-11-20; old ones in `backup/robot-XRP-220ec-2026-11-20-before-phase4/`). Boots to WAITING; over Bluetooth START -> TELEOP, RESET -> WAITING, no errors. Servo pins checked on the board: SERVO_1-4 = GPIO 6, 9, 7, 8. Robot sends with indications one at a time, so ERR alternates with STATE
- [x] Teacher: drove XRP-220ec with the new files and a real gamepad (2026-11-20)
- [x] Website (signed out): shows tetrix.py, tetrix_engine.py, tetrix_match.py in `/`; edit + Run saves the file to the robot (checked byte-for-byte: only the edited line changed) and keeps the launcher on /tetrix_match.py (2026-11-20). Watch out: a tab the website restores from an earlier session can show an OLD copy; close it and reopen the file from the list
- [x] Driver station after the website edit: servo on port 1 went to 45 with A (teacher, 2026-11-20). The Phase 4 "done when" test passed on XRP-220ec
- [x] Website signed in with Google (2026-11-20): files live in Google Drive (`XRPCode/...`). Run copies the file to the robot as `/gusers/<name>/<file>` and points the launcher there, so the robot runs that copy at power-on (last Run wins, signed in or out). Imports still come from `/` (`sys.path` = `''`, `.frozen`, `/lib`; cwd `/`), so `/tetrix_engine.py` and `/tetrix.py` are always used; a stray `tetrix.py` in a student's Drive folder (e.g. the old `Square_Test/tetrix.py`) is copied to the robot but NOT imported. Drive files arrive with Windows line endings (harmless). The website also left an empty `/XRPCode/my_robot.py.py` on the robot (removed 2026-11-20; it may reappear when students create files)
- [x] Try the whole workflow in the website with a student-style example (servo on a button) (2026-11-20)
- [x] Short student guide (2026-11-20): Claude Doc "TETRIX Robot: Student Programming Guide", https://claude.ai/artifact/A2dUgtZ514hEMpMBeDvYwm (examples checked against the real `Pad`/servo code)

Done when: a student can open one file in the website, add a servo on a button, press Run, and drive it from the driver station.

## Phase 5: Field program (Python)

Goal: one laptop runs a match for up to 3 robots with 3 gamepads and starts all robots at the same moment. Decided 2026-11-20 (teacher): the Python driver station is good enough, so the field program is Python too (bleak + pygame-ce, like `pc_controller.py`); the web version moves to Future ideas. The single-robot driver station stays for practice.

Bluetooth rate (the main risk)
- The XRP's receive channel accepts only acknowledged writes (`_FLAG_WRITE` only, checked in `lib/ble/ble_uart_peripheral.py`), so each gamepad line waits ~115 ms for the robot's reply: ~9 lines a second per robot, measured with one robot.
- Sent one robot after another from one loop, 3 robots would get ~3 a second each. So **each robot gets its own sender task** and the writes overlap. Unknown: whether Windows slows each connection when it holds 3. Measure first.
- Driving at ~9 a second = 0.1-0.2 s lag (today's feel). Down to ~4 a second still stays under the robot's 500 ms watchdog but feels sluggish.
- A quick button tap could fall between two lines, so the field program latches each press until it has been sent once.

Steps
- [x] Rate test with both robots at once, no motion (`laptop/rate_test.py`, 2026-11-20): alone 8.4 lines/s each; both at once 8.3 and 8.4 lines/s, median gap 120 ms, worst 181 ms, no gaps over 300 ms, no errors. Two parallel connections cost nothing. Rerun with 3 robots when a third exists
- [x] Decision: send each robot's gamepad line as fast as it acknowledges (~8 a second), one sender task per robot; nothing else must change
- [x] Field program `laptop/field_controller.py` built 2026-11-20: setup screen (1-9 adds/removes robots from the list, up to 3, colored Red/Blue/Green; last field remembered in `field_settings.json`), gamepad START claims the next robot without a gamepad (robot blinks, gamepad rumbles), BACK lets go, C clears claims; autonomous on/off and length on the setup screen (same `match_settings.json` as the driver station)
- [x] Match screen: one panel per robot (connection, state, updates/s, gamepad, ROBOT CODE ERROR) plus one shared autonomous/teleop clock; SPACE = start all, R = stop all; a dropped robot reconnects on its own while the others keep playing. Gamepads only reach robots on the match screen; quick button taps are held until sent
- [ ] Gamepads on USB or an Xbox Wireless Adapter, not Bluetooth (they would share the radio with the robots)
- [x] Robots need no changes (same messages as the driver station)
- [x] Bluetooth test with both robots through the field program, no motion (2026-11-20): both connected in ~6 s, START put both in TELEOP at once at 8.0 updates/s each, R put both back to WAITING, removing a robot disconnected it cleanly
- [x] Teacher: real match with 2 gamepads claiming 2 robots, wheels up then on the floor; unplug a gamepad / switch a robot off mid-match (2 robots, 2026-11-20)
- [x] 3 robots at once (2026-11-30), no motion: rate_test.py 7.9-8.2 lines/s each (alone 8.2-8.4), worst gap 239 ms, none over 300 ms; the field program itself connected all 3 in ~5 s, START -> all TELEOP at 7.5-8.5/s, R -> all WAITING. (rate_test.py first dropped the 2nd robot: it connected robots one after another without sending, so early ones hit the robot's 10 s silence hang-up; fixed with a keep-alive.)
- [x] Teacher: real 3-robot match with 3 gamepads (2026-11-30): it worked
- [x] Test with the two robots, then three (three: 2026-11-30, with the stock XRP)

## Added 2026-11-30: selectable drive style

Teacher request: switch between 1 one stick, 2 two-stick arcade (left stick drives, right stick turns), 3 tank, from the driver stations.
- [x] Robot: new `MODE,<1|2|3>` message, kept in `pad.drive_mode` (default 2, survives the watchdog's `pad.clear()`); `bot.drive_pad(pad)` in `tetrix.py` drives in that style; the student file's default drive line is now `bot.drive_pad(pad)` (students can still write their own `arcade`/`tank` line). Robots without the update ignore `MODE`.
- [x] Driver station: third Settings row "Drive", saved in `match_settings.json`, sent on connect, on change and before each START (own write, so every write stays within 20 bytes). Arrow keys and calibrated non-standard pads follow the mode.
- [x] Field program: a driver presses X on their gamepad on the setup screen to cycle their robot's mode; shown on the panel, saved per robot in `field_settings.json`, sent on connect, on change and at START.
- [x] Offline tests: motor values for each mode, bad MODE lines ignored, arrow-key mapping, Settings row, field X cycling and saving.
- [x] `laptop/update_robot.py`: plug in one robot, it identifies it, backs up, copies the three files with that robot's board and restarts it.
- [x] All three robots updated with `laptop/update_robot.py` (2026-11-30): XRP-4a615 V1, XRP-220ec V2, XRP-313a5 XRP; each backed up, launcher OK, restarted to WAITING
- [ ] Teacher: drive each style (1, 2, 3) on one robot; in the field program, X changes a driver's style

## Added 2026-12-01: field color on each robot's light, fixed spots

Teacher requests (2026-11-30): in the field program each robot's status light shows its field color, and updates when the robot changes spot; a robot's number key cycles it through the free spots.
- [x] Robot (`tetrix_engine.py`): `COLOR,<r>,<g>,<b>` from the laptop replaces orange in the status light (solid waiting, flashing in a match) and the identify blink; `COLOR,-` or the laptop disconnecting -> orange again. Handled while waiting, in autonomous and in teleop. Robots without it ignore the message.
- [x] Field program: LED colors red (255,0,0), blue (0,40,255), green (0,255,0); sent on connect, at START, and when a robot moves to another spot (with a BLINK so everyone sees which robot moved).
- [x] Field program: three **fixed spots** (`spots` list; `slots` is the filled ones in spot order). A robot's number key: first free spot -> next free spot after its own each press -> off the field when none is free after it. Taking a robot off leaves its spot empty (nobody else moves or changes color). `field_settings.json` saves `spots` (older files with only `robots` still load).
- [x] Offline tests: light logic on a fake LED (colors, flashing, identify, clamping, garbled lines, reset on disconnect); spot cycling, removal, full field, match lock, save/restore.
- [x] Live on XRP-313a5 (2026-12-01): COLOR red/blue/green, flashing in a match, green identify, orange after disconnect; then the field program's spots and colors: teacher: "it works".
- [x] Update XRP-220ec and XRP-4a615 (2026-12-01, `update_robot.py`): all three robots now have the field color light
- [x] Extra RGB light on RGB OUT (teacher plans one single LED on the V2 board's CN4): `RGB_OUT_LEDS = 1` in `tetrix_engine.py`, the status light writes the board LED + 1 down the same chain (repo, 2026-12-01; offline-tested)
- [x] XRP-220ec (2026-12-02): updated; the teacher's single RGB light on CN4 matches the board light (5V needs the robot's power switch on: it's the XRP's battery-made "Servo Power 5V"). It stayed dark at first; a direct 8-pixel test lit it, and since then it works. If it ever flickers or misses changes, the 3.3 V data is marginal for that 5 V LED: a diode (e.g. 1N4001) in its 5V wire or a 74AHCT125 fixes it
- [ ] XRP-4a615 and XRP-313a5: `update_robot.py` when they get an extra light (harmless before that)

## Windows app: MPRobotics GameField (started 2026-12-08)

Teacher request: the field program as a real Windows app (option chosen: Python + Qt/PySide6, reusing the proven Bluetooth code), portable (copy the folder), with the Python programs kept as the backup (no plans to delete them). A matching single-robot app comes later.

Design (teacher, 2026-12-08)
- Window: classic menu bar (File: open/save/save-as field layout, clear field, exit; Match: start F5, stop F6, autonomous settings; Robots: rename, blink all; View: controller test; Help), match banner with Start/Stop buttons, then three columns: **Field** (Red, Blue, Green boxes, each with a robot slot, a controller slot and a Drive dropdown), **Robots** (every robot that's on), **Controllers** (Xbox pads + a single "Keyboard (arrow keys)" entry).
- Robots and controllers are dragged onto a spot independently, in any order. Dropping onto a taken slot **swaps** (from a list: the old one goes back to the list). Dragging back to its list takes it off the field. Nothing moves during a match.
- The **drive style is picked with the mouse** (per spot); the gamepad's X no longer changes it.
- Keyboard drives with the arrow keys, only while the window is selected.

Built 2026-12-08 (`app/`): `field_app.py` (Qt window, qasync event loop, bleak `allow_sta()`), `links.py` (RobotScanner, RobotLink = the field program's sender; DemoScanner/DemoLink), `xinput.py` (Xbox pads through Windows XInput: up to 4, no calibration, works when the window isn't selected, rumble; DemoPads), `protocol.py` (messages, shared with the robots' format). `--demo` = pretend robots and controllers. `--selftest` = quick packaged-app check. `build_portable.bat` -> `app/dist/MPRobotics GameField/` (114 MB, `MPRobotics GameField.exe`, README, a demo launcher). Settings and layouts are saved next to the exe; nicknames are imported from `laptop/robots.json` on first run.
- [x] Demo-mode tests (hidden window): any-order placing, swap, list -> taken spot, remove, controller swap + rumble, mouse drive mode sent to the robot, COLOR on place/move, full match (autonomous countdown, teleop with live pad values, centered values outside a match), drag refused during a match, layout save/clear/reload, autosave
- [x] Portable build copied to another folder: self-test PASS (bleak, XInput, demo match)
- [x] (2026-12-08, teacher request) Blink one robot: a Blink button in each spot box, Robots > Blink one robot..., double-click or right-click a robot card
- [x] (2026-12-08, teacher request) Live controller picture on every controller card (`app/pad_widget.py`): buttons/bumpers/D-pad light up, triggers fill, stick dots move; Keyboard card shows arrow keys. Live only between matches (dimmed during a match). Tested with set inputs and in demo mode
- [x] `build_portable.bat` now builds outside OneDrive (OneDrive locked files mid-build and broke one build) and keeps the *.json settings/layouts in `dist\MPRobotics GameField`
- [x] (2026-12-08, teacher request) Pause / Resume button under each Blink: the paused robot gets a centered, nothing-pressed controller (stays connected, shows PAUSED). Autonomous still runs the robot's own program; the pause holds from driver control on
- [x] (2026-12-08, teacher request) New controller drawing (own outline style) and a new View > Controller test window: a panel per controller with value tiles named like the robot code (pad.a, pad.left_y...), two stick circles and a big picture that lights up
- [ ] PS4 / other non-Xbox controllers: XInput only sees Xbox-style pads. Options: DS4Windows on the laptop, or add a DirectInput/SDL reader to the app
- [x] (2026-12-09, teacher request) Connection health bars on robot cards (app only: updates/s + seconds since the robot last answered; `protocol.link_health`). Windows can't give signal strength of a connected BLE device
- [x] (2026-12-09, teacher request) Battery gauge on robot cards: engine sends `BATT,<raw ADC>,<board>` every third status line (`BATTERY_PIN = "BOARD_VIN_MEASURE"`); app converts with `BATT_VOLTS_PER_COUNT` and `BATT_RANGE` in `app/protocol.py`. Demo-tested
- [ ] Battery: check BOARD_VIN_MEASURE and the volts-per-count scale on a real robot (meter), confirm TETRIX battery type for BATT_RANGE, then update all 5 robots
- [x] (built 2026-12-09; start-up button not yet run on a robot) Menu "Diagnostics" > USB robot check: find the robot on USB, explain problems in plain words (no port, port busy, not answering, MicroPython/board version, 1st-gen XRP), read `/main.py` for the power-on program and offer to make `tetrix_match.py` the start-up program (backup first, same as `update_robot.py --set-launcher`). Start by finding why 1st-gen XRPs didn't connect to the updater (likely USB ID filter `XRP_USB_ID` = 1B4F:0046 only)
- [x] (2026-12-09) Battery input checked on XRP-220ec: `BOARD_VIN_MEASURE`, volts = raw x 14/65536 (XRPLib). It read 9.52 V = the step-down converter's output, not the 12 V battery. Teacher chose: show it as "XRP power" on TETRIX robots (lightning bolt, yellow/red only when the supply sags); stock XRPs show a real battery level (4 AA straight in)
- [ ] With hardware: Xbox pads through XInput (numbering, rumble, sticks/buttons), real robots over Bluetooth inside the Qt app, keyboard driving, a 3-robot match
- [ ] Then: the matching single-robot app

## Phase 6 (later): Extra motors

Students control them from `teleop` the same way as servos (Phase 4). Servo-pulse motor controllers (for example REV SPARK Mini) on servo ports S1-S4, encoders on the free encoder inputs of Motor L/R/4 after checking TETRIX encoder voltage.

## Future ideas (not scheduled)

Ideas worth keeping, beyond Phase 6. None of these start without a decision.

- **Web driver station and web field program.** Deferred 2026-11-20 (teacher: the Python driver station is good enough for now). Browser test passed: Chrome on the teacher's laptop connected to a robot, blinked it and read the gamepad (`web/bluetooth_test.html`, started by `web/start_test.bat`). Then maybe a web server (HTTPS) so laptops and Chromebooks need nothing installed. Must keep the teacher's requirement: a warning that the page has to stay open and in front during a match.
  Web driver station design (planned 2026-11-20, then deferred):

  Goal: a web page in Chrome does everything the Python driver station does, with buttons, dropdowns and the mouse instead of key presses. Decided 2026-11-20 (teacher): web version, local on the laptop first, maybe a web server later. The browser test passed the same day (`web/bluetooth_test.html`: connect, BLINK, gamepad).

  How it works
  - One page, `web/driver_station.html` (plain HTML + JavaScript, no install, no build step), served from the laptop by a starter like `web/start_test.bat` (`python -m http.server` on 127.0.0.1, opens Chrome even when Firefox is the default). Later the same files can go on a web server (HTTPS).
  - Robots need **no changes**: same messages as the Python driver station (`P...` gamepad line, `AUTO,n`, `START`, `RESET`, `STOP`, `BLINK`, `BYE`; robot sends `STATE,...` and `ERR,...`).
  - Bluetooth: Web Bluetooth, write-with-response on RX, indications on TX. Only one write at a time per robot (Chrome refuses overlapping GATT writes), so commands (START, RESET, ...) go first and the gamepad line fills the rest, as fast as the robot acknowledges (~9 a second measured).
  - Gamepad: the browser's Gamepad API with the standard mapping, the same names as `pad` (A, B, triggers as 0-1, D-pad ...). Arrow keys still drive.
  - Picking a robot: Chrome's own chooser (it lists `XRP-` robots). Chrome asks once per session; check whether it can reconnect to a remembered robot without asking (`navigator.bluetooth.getDevices()`).
  - Settings saved in the browser (per laptop): robot nicknames, autonomous on/off and length. An export/import button to copy them to another laptop.

  Screens (same match flow as Python)
  - Robot: connect / switch robot / blink / disconnect, nickname, connection and signal state.
  - Match banner: NOT CONNECTED, READY, AUTONOMOUS countdown (red last 5 s), PICK UP CONTROLLERS, DRIVER CONTROL clock, ROBOT CODE ERROR.
  - Buttons: Start match, Stop match (also gamepad START / BACK, SPACE / R).
  - Settings panel: autonomous ON/OFF, length 1-120 s (only between matches).
  - Gamepad panel: live values by `pad` name.

  **Keep-the-page-open warning (teacher requirement)**
  - A permanent notice on the page: "Keep this page open and in front during a match. If you switch tabs, minimize the window or close it, the robot stops."
  - Chrome slows timers in background tabs, so the gamepad line stops and the robot's 500 ms watchdog stops the motors. That is the safe result, but it looks like a broken robot, so the page must say so:
    - When the page is hidden or loses focus during a match: a full-width red warning ("Page was hidden - the robot stopped. Keep this page in front.") that stays until dismissed, and an entry in the match log.
    - Closing or reloading the tab during a match asks "Leave this page? The match will stop." first (`beforeunload`), and sends STOP + BYE on the way out.
    - Ask the screen to stay awake during a match (Screen Wake Lock), so a sleeping laptop doesn't stop the robot.

  Tests (wheels off the ground, then on the floor)
  - [ ] Connect, blink, disconnect, switch robots; robot reappears for other laptops after Disconnect
  - [ ] Full match on both robots: countdown in step with the robot, autonomous off, stop/restart, ROBOT CODE ERROR shown
  - [ ] Gamepad: every `pad` name reaches the robot (servo on A/B, toggle on X); arrow keys drive
  - [ ] Switch tabs / minimize during teleop: robot stops within 0.5 s and the warning shows; closing the tab asks first
  - [ ] Same results as the Python driver station; the Python one stays as the backup until this passes

  Done when: a full match on each robot from the web page, with the warnings working.
- **Stock XRP robots: DONE 2026-11-30** on XRP-313a5 (a stock XRP kit, older software: MicroPython 1.25, XRPLib 2.1.3; its Bluetooth code is identical, so the engine and both laptop programs work unchanged). `TetrixBot("XRP")` in `tetrix.py` drives Motor L/R through XRPLib's `EncodedMotor` (`set_effort`, `get_position_counts`, brake at zero) instead of the MDD10A; the TETRIX paths are unchanged. Calibrated on the floor: 971 counts per foot (measured with a ruler; the wheels are ~5.84 cm, not 6), stop 40 counts early, MIN_SPEED 0.35 (at 0.25 the small motors stalled turns at 74-86 degrees), same KP per foot as TETRIX. Results: 1 ft = 12 in on the ruler, turns 89.6 / -89.5 degrees, straight within ~5 degrees, 8.4 gamepad lines/s over Bluetooth; the teacher drove it with a gamepad from the driver station. The student file's last line is `run_match(autonomous, teleop, board="XRP")`. Not done: students calling XRPLib's own `straight()`/`turn()` directly are not stopped instantly by R (idea kept: wrap `set_effort` and raise `MatchStopped`).
- **Scores and leaderboards.** In steps: (1) local scoreboard on the field page, (2) a hosted leaderboard for this school with teacher-entered results, (3) a league with other schools: teacher accounts, a shared game manual, verified results. Use team names, not student names (FERPA/COPPA).

## Ongoing, any time

- There are only 2 robots: XRP-220ec (V2 wiring) and XRP-4a615 (V1). Both have the Phase 4 files (2026-11-20)
- Second laptop: copy the new `laptop/pc_controller.py`
- Power: use the 12 V to 9 V converter (XRP barrel jack takes 4.8-11 V)
