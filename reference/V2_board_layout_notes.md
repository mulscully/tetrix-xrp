# V2 adapter board: layout notes (Phase 3)

Started 2026-11-19. Sources: the teacher's Onshape bracket (`Mounting Bracket Pt.3.step`) and SparkFun's
XRP Controller KiCad layout (github.com/sparkfun/SparkFun_XRP_Controller, `Hardware/SparkFun_XRP_Controller.kicad_pcb`, rev v20, 2024-12-12).
All dimensions in mm.

## Bracket (Onshape "Part 1")

- Base plate 156 x 104, 5 thick (Z 0-5). Grid of 3.8 mm holes on an 8/16 mm staggered pattern (TETRIX-style), cross-braced frame.
- Eight standoffs, 8 OD / 3.8 hole, 10 tall (Z 5-15). Board undersides sit at Z = 15.

| Standoffs | Centers (bracket X, Y) | Spacing | Board |
| --- | --- | --- | --- |
| A | (-56.52, 5.79), (-56.52, 64.21), (-7.62, 5.79), (-7.62, 64.21) | 48.90 x 58.42 | **XRP Controller** (its holes are 58.42 x 48.895, turned 90 degrees) |
| B | (6.63, 7.06), (6.63, 62.94), (85.37, 7.06), (85.37, 62.94) | 78.74 x 55.88 | **MDD10A** (by elimination; confirm) |

## XRP Controller (SparkFun KiCad, top view, origin = board bottom-left, Y away from the USB edge)

- Board 63.50 x 53.975. Mounting holes (3.1 drill) at (2.54, 2.54), (60.96, 2.54), (2.54, 51.435), (60.96, 51.435).
- Near edge (Y ~ 0-8): barrel jack (12.70, 8.00), USB-C (31.75, 8.00), power switch (48.90, 3.17), buttons at X 55.25.
- Header rows (1x20, pad 1 at Y 3.175, pad n at Y = 3.175 + (n-1) x 2.54, pad 20 at Y 51.435):
  - J7 outer-left X 20.32, **J6 inner-left X 22.86**, **J5 inner-right X 40.64**, J4 outer-right X 43.18. Inner rows are 17.78 (0.7") apart (Pico spacing).

V2 pins (both at the far end from USB-C, same heights):

| Pad | Y | J6 (X 22.86) | J5 (X 40.64) |
| --- | --- | --- | --- |
| 16 | 41.275 | GP19 (MDD10A DIR2) | GP12 (left encoder A) |
| 17 | 43.815 | GP18 (MDD10A PWM2) | GP13 (left encoder B) |
| 18 | 46.355 | GND | GND |
| 19 | 48.895 | GP17 (MDD10A DIR1) | GP14 (right encoder A) |
| 20 | 51.435 | GP16 (MDD10A PWM1) | GP15 (right encoder B) |

Other useful pins: J6 pad 5 = 3.3V, pad 10 = GP44 (line L), pad 11 = RUN, pad 12 = GP22; J5 pad 1 = GP0 (dist trig), pad 3 = GND;
J7 pad 6 = 5V; J4 pad 1 = GP36 (USER button). Full list: J7 VBATT, VRAW, GND, VIN_EN, VIN, 5V, NEOPIXEL_OUT, GND, GP41, GP40,
POWER_GOOD, GP23, GND, GP35, GP34, GP31, GP30, GND, M_L/3 FAULT, M_L/3 VREF. J4: GP36, BOOTSEL, GND, IMU_INT2, IMU_INT1, GP38, GP39,
GND, GP42, GP43, RADIO_GPIO1, RADIO_GPIO2, GND, GP24, GP25, GP32, GP33, GND, M_R/4 VREF, M_R/4 FAULT.

So the V2 board needs only two 1x5 male headers on the inner rows (pads 16-20), 17.78 apart, each with its own GND.

## XRP on the bracket (confirmed 2026-11-19: USB-C faces the bracket's outer edge)

Face-up, turned 90 degrees clockwise: **bracket X = XRP Y - 59.06, bracket Y = 66.75 - XRP X**. Checks exactly against all four
standoffs A. XRP outline on the bracket: X -59.06 to -5.09, Y 3.25 to 66.75 (USB edge at X -59.06, next to the bracket edge at -64).

V2 pins in bracket coordinates (the far end of the headers faces the MDD10A):

| Signal | Bracket X | Bracket Y |
| --- | --- | --- |
| GP19 / GP18 / GND / GP17 / GP16 (J6 pads 16-20) | -17.785 / -15.245 / -12.705 / -10.165 / -7.625 | 43.890 |
| GP12 / GP13 / GND / GP14 / GP15 (J5 pads 16-20) | -17.785 / -15.245 / -12.705 / -10.165 / -7.625 | 26.110 |

The pin nearest the MDD10A (pad 20, X -7.625) is about 2.5 mm inside the XRP's edge; the gap to the MDD10A standoffs (X 6.63) is about 14 mm.

## MDD10A REV2.0 (Cytron drawing + teacher's photos, 2026-11-19)

- Board 84.5 x 62, holes 78.74 x 55.88 (= standoffs B, confirmed).
- Input: **5-pin white shrouded wire-to-board connector**, order **DIR1, PWM1, DIR2, PWM2, GND**, on the edge facing the XRP,
  roughly centered between the two holes on that edge and nearly in line with them (estimated from the drawing, NOT measured).
- **Measured 2026-11-19: the connector is centered along its edge** (pin 1 to one board end = pin 5 to the other end; ~25.5 mm).
  MDD10A board edges on the bracket: Y 4.00 to 66.00, so the pins are at **Y = 29.92 (DIR1), 32.46 (PWM1), 35.00 (DIR2),
  37.54 (PWM2), 40.08 (GND)**. The XRP's two pin rows (Y 26.11 and 43.89) are also centered on Y = 35.00: the V2 board is
  symmetric about Y = 35.
- MDD10A edge facing the XRP is at bracket X = 6.63 - 2.88 = 3.75. Measured 2026-11-19: board edge to the FAR side of the pins
  = 2.9 mm, so pin centers ~2.5 mm (taken as 2.54) from the edge: **pin row at bracket X = 6.29**.

## V2 connector placement (bracket coordinates, mm)

| Connector | Pins in order | X | Y |
| --- | --- | --- | --- |
| XRP J6 pads 16-20, 1x5 male (down) | GP19, GP18, GND, GP17, GP16 | -17.785 -> -7.625 (2.54 steps) | 43.890 |
| XRP J5 pads 16-20, 1x5 male (down) | GP12, GP13, GND, GP14, GP15 | -17.785 -> -7.625 | 26.110 |
| MDD10A, 1x5 female (down, into the shroud) | DIR1, PWM1, DIR2, PWM2, GND | 6.29 | 29.92 -> 40.08 (2.54 steps) |

Wiring: GP16->PWM1, GP17->DIR1, GP18->PWM2, GP19->DIR2, GND->GND (both XRP GNDs tied).
Core board about X -20.5..+9, Y 23..47 (29 x 24) before the two encoder connectors. Symmetric about Y = 35.

Heights (from each board's top surface; both boards' undersides sit on 10 mm standoffs at bracket Z = 15):
- XRP female header top: **8.52 mm** (measured 2026-11-19; standard 8.5 mm female header).
- MDD10A white shroud top: **11.50 mm** (measured 2026-11-19). The shroud is 2.98 mm taller than the XRP header.
- Stack: the V2 board's underside rests at ~11.5 mm (shroud top). XRP side: a standard male header (2.5 mm plastic) soldered to
  the V2 board leaves ~0.5 mm gap above the XRP's female header; pins still engage ~5.5 mm. Standard parts, board level.
- Checked 2026-11-19: the seated 1x5 female socket sits **flush** with the shroud top. **Stack settled: standard 8.5 mm female
  header on the MDD10A side, standard male headers (2.5 mm plastic) on the XRP side; V2 board level at 11.5 mm.**
  (Assumes both boards are the same thickness; a difference shifts the XRP-side gap by that amount.)
- Board thicknesses (for the Z stack): XRP 1.6 mm (KiCad 1.59936); MDD10A assumed 1.6 mm (check).

EasyEDA: export the V1 board as-is (don't change it first); V2 is made from a copy once the layout is agreed.
- Current robot: the V1 "XRP Interface Board V0.3a" (blue) plugs into the XRP header with GP16-23; it has CN1/CN2 encoder
  connectors (Right/Left Motor, with 5V and GND) and a "Motor Control" header cabled to the MDD10A. Power on that robot: a
  12 V -> 5 V 5 A converter into the XRP barrel jack (9 V converter recommended instead).

### Open problem: mating with the MDD10A's shrouded connector
- A. Keep a short 5-wire cable from the V2 board to the MDD10A (no MDD10A changes).
- B. Plain 1x5 female socket under the V2 board pushed into the shroud (only if it fits: needs 2.54 pitch and room inside the shroud).
- C. Replace the white connector on each MDD10A with a plain 1x5 male header.
Pitch check (teacher, calipers, 2026-11-19): pin 1 to pin 5 same-edge = **10.34 mm** (2.54 pitch = 10.16, JST-XH 2.5 pitch = 10.0);
outside-to-outside 11.11 mm (implies ~0.77 mm pins). Conclusion: **2.54 mm pitch, a 2510/KK-style shrouded header**, so option B
is possible. **Test fit 2026-11-19: a plain 1x5 female header fits in the shroud. Decision: option B (one solid board).**
V2 board = two 1x5 male headers down into the XRP's inner rows (J6/J5 pads 16-20) + one 1x5 female socket down into the MDD10A shroud.

## V1 board (from the EasyEDA Standard exports in this folder, "XRP Interface Board V0.9a")

| Part | What | Nets |
| --- | --- | --- |
| U1 2x20 male (HDR-TH 40P) | On the XRP's left header (J6/J7). Column k (1..20) = XRP pad 21-k; even pads = J6, odd = J7 | pad 2 GP16, 4 GP17, 6 GND, 8 GP18, 10 GP19, 12 GP20, 14 GP21, 18 GP22, 17 GP23, **29 = 5V (XRP J7 pad 6)** |
| CN1 "Right Motor" 1x4 | Right encoder | 1 5V, 2 GP23 (B), 3 GND, 4 GP22 (A) |
| CN2 "Left Motor" 1x4 | Left encoder | 1 5V, 2 GP21 (B), 3 GND, 4 GP20 (A) |
| CN3 "Motor Controller" 1x5 | Cable to MDD10A | 1 GND, 2 GP18, 3 GP19, 4 GP16, 5 GP17 |

Encoders are powered from the XRP's 5V pin (that rail is off when the robot's power switch is off).
EasyEDA <-> bracket (mm): **bracket X = -7.625 - (x_e - 1037.46), bracket Y = 43.89 + (y_e - 787.02)** (V1 is the bracket
layout turned 180 degrees). Checked: U1's 5V pad lands on XRP J7 pad 6; CN3 lands in the gap between the boards (as in the photo).

## V2 proposal (2026-11-19) - V1 plus two additions

Keep U1 (unchanged, its GP20-23 pins become unconnected), CN1 and CN2 (same places and pin order) with new nets:
CN1 Right: 1 5V, 2 **GP15** (B), 3 GND, 4 **GP14** (A). CN2 Left: 1 5V, 2 **GP13** (B), 3 GND, 4 **GP12** (A).

New parts, positions relative to **U1 pad 2 (GP16)**, EasyEDA axes (Y down on screen):

| Part | Pins, pin 1 first | dX | dY |
| --- | --- | --- | --- |
| J5 1x5 male, into XRP J5 pads 20..16 | GP15, GP14, GND, GP13, GP12 | 0, +2.54, +5.08, +7.62, +10.16 | -17.78 |
| MDD10A 1x5 female (replaces CN3) | DIR1=GP17, PWM1=GP16, DIR2=GP19, PWM2=GP18, GND | -13.91 | -13.97, -11.43, -8.89, -6.35, -3.81 |

Absolute EasyEDA (mm): J5 at x 1037.46..1047.62, y 769.24; socket at x 1023.55, y 773.05..783.21.
Outline (EasyEDA mm): (1028.1,766.5) (1094.7,766.5) (1094.7,792.9) (1074.4,792.9) (1074.5,805.4) (1028.1,805.3) (1028.1,786.2)
(1021.0,786.2) (1021.0,770.4) (1028.1,770.4): V1's body extended to y 766.5 for J5, plus a 7 x 16 tab over the socket only
(MDD10A buttons stay uncovered). Drawing: produced 2026-11-19 (v2_layout.py in the session scratchpad).
Ground: tie all GNDs (U1 pad 6, J5 pin 3, socket pin 5, CN1/CN2 pin 3); a ground pour on both layers is easiest.
Before ordering: print the PCB 1:1 and lay it over the real XRP and MDD10A.

## V2 PCB file (2026-11-19)

`PCB_XRP-HAT-V2_from-Claude_2026-11-19.json` (EasyEDA Standard source), built by `make_v2_pcb.py` from the V1 export
(V1 files untouched). Checked from the file: every pad's net and position matches the tables above; 162 unique ids.
- CN1/CN2 nets changed; U1 pads 12/14/17/18 unconnected; old GP16-23 copper and CN3 ground runs deleted; 5V/GND traces between
  U1, CN1, CN2 kept.
- CN3 is now the MDD10A socket (V1's 1x5 footprint moved), numbered by position: **pin 1 = DIR1 = GP17**, 2 GP16, 3 GP19,
  4 GP18, 5 GND. (V1's CN3 numbering ran the other way, which the V1 cable reversed.)
- J5 = the same 1x5 footprint turned 90 degrees: pin 1 GP15, 2 GP14, 3 GND, 4 GP13, 5 GP12. Its 3D model outline was dropped.
- New connections arrive as ratlines; nothing new is routed. (V2 schematic: see below.)
- To do in EasyEDA: route, DRC, fix silkscreen (title V0.9a, old "Motor Control"/"G"/"5V"/"GND" labels, J5/CN3 designators),
  print 1:1 and check on the real boards.

### Added later on 2026-11-19: extra connectors (teacher chose all three)

The old "J5" is now designator **U2** (it plugs into the XRP like U1). New headers in V1's spare strip (EasyEDA y 801.0 mm):

| Part | Pins, pin 1 first | EasyEDA x of pin 1 (mm) | U1 pads used (XRP pin) |
| --- | --- | --- | --- |
| CN5 AUX 1x6 | GND, 3V3, GP20, GP21, GP22, GP23 | 1034.00 | 12 (J6 15), 14 (J6 14), 18 (J6 12), 17 (J7 12), 32 3V3 (J6 5) |
| CN6 ANALOG 1x4 | GND, 3V3, GP44, GP45 | 1051.00 | 22 (J6 10), 24 (J6 9) |
| CN4 LED 1x3 | GND, 5V, NEOPIXEL_OUT | 1063.00 | 27 NEOPIXEL_OUT (J7 7), 29 5V (J7 6) |

Extra U1 grounds: pads 16 (J6 13), 25 (J7 8), 26 (J6 8). All 22 U1/U2 nets cross-checked against SparkFun's KiCad pin names: all OK.
Notes: GP20/21 still drive the XRP's (unused) Motor 3 driver inputs and GP22/23 are its encoder inputs, so use CN5 mainly
for inputs. GP44/45 are the line-follower pins (analog-capable; don't plug in the line sensor if they are used).
CN4 continues the XRP's RGB LED chain: code drives 1 + N LEDs on GPIO37, no extra pin. Its data is 3.3 V; most 5 V strips
accept it on a short wire, otherwise add a 74AHCT125.

### SparkFun header pin numbers (their "XRP Controller Expansion Pinout" chart, 1-80)

KiCad row/pad -> chart pin: right inner J5 pad n = pin n (GPIO00 = 1 ... GPIO15 = 20); right outer J4 pad n = 40 + n
(GPIO36 = 41); left inner J6 pad n = 41 - n (GPIO16 = 21 ... VBUS = 40); left outer J7 pad n = 81 - n (ML/3 VREF = 61 ...
VBATT = 80). Checked: KiCad NEOPIXEL_OUT (J7 pad 7) = chart **pin 74 "RGB_OUT"**; J7 pad 6 5V = pin 75 "Servo Power 5V".

V2 by chart pin: MDD10A GP16-19 = 21, 22, 24, 25. AUX GP20-23 = 26, 27, 29, 69. ANALOG GP44/45 = 31, 32.
Encoders GP12-15 = 16, 17, 19, 20. LED data = 74. 5V = 75. 3.3V = 36. GND = 18, 23, 28, 33, 73.
On the board, label CN4's data pin `DATA` (it feeds the strip's DIN).

### Silkscreen label plan (teacher adds in EasyEDA; ~1.0-1.2 mm text, 0.15 mm line, top silkscreen)

- Title: `TETRIX XRP ADAPTER V2` + date; `Encoders GP12-15 | Motors GP16-19`.
- CN1 `RIGHT ENC` / CN2 `LEFT ENC`: pins `5V B G A`. CN3 `MDD10A`: `DIR1 PWM1 DIR2 PWM2 G` and an arrow `MDD10A ->` toward the driver.
- CN4 **`LED (RGB_OUT)`** (decided 2026-11-19; matches SparkFun's chart pin 74): `G 5V DATA`, note `NeoPixel strip (servo cable OK)`. CN5 `AUX 3.3V`: `G 3V3 20 21 22 23`. CN6 `ANALOG 3.3V`: `G 3V3 44 45`.
- `3.3V ONLY` next to CN5 and CN6. Pin-1 mark (triangle or dot) on every connector. U1 and U2: `XRP`.
- Remove/move: old title "XRP Interface Board V0.9a" (overlaps CN4-6), V1's "Motor/Control", "G", "5V", "GND" leftovers,
  the "HEADER20X2_C9900011065" part-number text.

### Teacher's routed board (screenshot 2026-11-19)

Routed in EasyEDA, silkscreen done: "MPRobotics 1168 / Malvern Preparatory School", team logo, "XRP Interface Board
V3.0 11/19/2026", "USB C" at the USB end, all connector pin labels (IO numbers) match the nets. Review points:
- Widen 5V and GND to CN4 (LED strip current) to >= 0.6-0.8 mm; encoders' 5V/GND too; or ground pour.
- Board says V3.0 but code/notes call this wiring "V2" (`TetrixBot("V2")`): align one or the other.
- DRC + no remaining ratlines; re-export so Claude can check trace-by-trace connectivity; 1:1 paper check.

### Copper check of the routed export (`PCB_PCB_XRP-HAT-V2_from-Claude_2026-11-19.json`, 13:36)

Geometry-based check (check_copper.py, session scratchpad): **all 18 nets connected correctly, no opens, no shorts between
signals.** 5V/GND widened to 0.6 mm. **Problem:** V1's old bottom-layer 5V route, now 0.6 mm wide, runs up past U1 pad 27
(RGB_OUT) at x 1069.38 mm (EasyEDA), **overlapping it by ~0.02 mm**, then jogs between pads 27/28 (0.065 mm gap) to pad 29.
Pad 28 = XRP GPIO46 / VIN measure (chart pin 34). Also 0.142 mm from the 5V trace to CN4 pin 3 (RGB_OUT).
Fix: re-route 5V into U1 pad 29 from below along its own column; neck down to ~0.3 mm near CN4; DRC at >= 0.15 mm; re-export.

**Re-check after the re-route (export 13:40, saved as `PCB_XRP-HAT-V2_from-Claude_2026-11-19.json`): PASS.** All 18 nets
correct, no opens or shorts, nothing overlapping; smallest gap between different nets 0.154 mm (5V/GND 0.6 mm traces past pins),
which meets a 0.15 mm rule. Remaining before ordering: EasyEDA DRC, 1:1 paper check on the real boards.
- Board relabeled **"V2"** (matches `TetrixBot("V2")`). A rectangle around "RGB OUT" had been drawn on TopLayer (copper, not
  touching anything, 0.71 mm from CN4's RGB pad); moved to TopSilkLayer by the teacher.
- **EasyEDA DRC: 0 errors** (teacher, 2026-11-19; track 0.254, clearance 0.152, via 0.61/0.305, object-to-outline 0.3 mm).
  **Ordered 2026-11-19** without the 1:1 paper check (teacher's choice; fit differences get fixed in the bracket).

### V2 schematic (2026-11-19)

`SCH_XRP-HAT-V2_from-Claude_2026-11-19.json`, built by `make_v2_sch.py` from the V1 schematic plus the routed PCB's nets.
Keeps V1's frame and symbols (U1 renamed **XRP** to match the PCB); every connection is a net label on a short wire at the pin;
adds U2, CN5 AUX, CN6 ANALOG, CN4 LED (RGB_OUT); title "XRP Interface Board V2", rev V2. Checked from the file: all 48
pin connections of all 8 parts equal the PCB's pad nets, no duplicate ids. It is documentation: the PCB was edited directly,
so **don't run Design > Update PCB** from it (it could re-place or re-link footprints and undo routing).

## Boards arrived (2026-12-01)

The V2 boards arrived as bare PCBs (not assembled). Photo next to a V1 board: `document/images/v1_v2_boards.jpg` (V2 left, V1 right). The silkscreen matches the plan: CN1 Right Motor (5V, IO15, GND, IO14), CN2 Left Motor (5V, IO13, GND, IO12), CN3 Motor Control (IO17, IO16, IO19, IO18, GND), U2, CN4 RGB OUT (GND, 5V), CN5 (GND, 3V3, IO20-23), CN6 (GND, 3V3, IO44, IO45), "XRP Interface Board V2 11/19/2026", "MPRobotics 1168 / Malvern Preparatory School" and the team logo. Next: solder one, check the fit on the bracket, repeat the Phase 2 tests.

## Still needed

- MDD10A: confirm it sits on standoffs B; position of its input header (pin 1 and pin order) relative to its mounting holes; which way it faces.
- Heights: top of the XRP's female headers above the XRP board; MDD10A header pin height above its board.
- The current EasyEDA board export.


## Ideas for a V3 board (teacher, 2026-12-09)

- **Real battery gauge:** the XRP's own `BOARD_VIN_MEASURE` only sees the step-down converter's ~9 V output (read 9.52 V on XRP-220ec), so it can't show the 12 V TETRIX battery's charge. Add a divider from battery + to an XRP analog pin, e.g. 47 k from battery + and 10 k to GND (12-14 V -> about 2.1-2.5 V, safe under 3.3 V; add 100 nF across the 10 k for a steady reading), into GP44 or GP45 (today's CN6 ANALOG). Then the robot code reads that pin instead and the app shows a real battery level (`BATT_RANGE`, `SUPPLY_BOARDS` in `app/protocol.py`).
- **A second motor controller (4 TETRIX motors), teacher 2026-12-09:** a second Cytron MDD10A (2 channels, 10 A each). Cytron makes no 4-channel 10 A version (its 4-channel FD04A is only ~1.5 A per motor, too weak for TorqueNADOs). The second MDD10A needs 4 XRP pins (DIR1, PWM1, DIR2, PWM2) on its own 1x5 "Motor Control 2" header (GND + 4 signals, same order as CN3), plus its own 12 V battery wiring. Candidate pins: GP20-23, today on CN5 AUX (any RP2350 pin can do PWM, but check the two PWM pins land on different PWM slices from GP16/GP18 or share their 20 kHz frequency). Encoders for motors 3 and 4 need 4 more free pins on top of that: still to find (the battery divider above already takes GP44 or GP45). Software: TetrixBot gets motor3/motor4 commands for students (arms, intakes), and V1 robots can't have it (their encoders use GP20-23).
  - **Preferred by the teacher (2026-12-09): I2C**, over the XRP's Qwiic connector (2 wires for any number of motors, no GPIO pins used). Search 2026-12-09: no off-the-shelf I2C/Qwiic driver does 10 A per channel (SparkFun Qwiic Motor Driver ~1.1 A, Seeed Grove I2C Motor Driver ~2 A, an RP2040 + Qwiic dual driver ~3.5 A). So the likely V3 design = **an I2C PWM chip driving MDD10As**: e.g. a PCA9685 (16-channel I2C PWM; each MDD10A channel = 1 PWM + 1 DIR output, so one chip could run up to 8 motors on 4 MDD10As). Check: PCA9685 PWM tops out near 1.5 kHz (MDD10A accepts up to 20 kHz: lower = some motor whine, still works?), its 5 V/3.3 V logic vs MDD10A inputs, and a MicroPython driver (small, could live in tetrix.py). Encoders for the extra motors still need pins, or an I2C encoder/counter chip, or none (timed moves for arms).
  - Today, without a V3 board: a V2 robot could already drive a second MDD10A from CN5 AUX (GP20-23), without encoders on those motors (timed moves only). Not tried.
