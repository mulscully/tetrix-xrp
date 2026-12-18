# V3 adapter board: design notes

Started 2026-12-15. V3 = the V2 board (`V2_board_layout_notes.md`, `XRP-AdapterV2.pdf`) with the changes below.
Pin facts checked against MicroPython's SparkFun XRP Controller pin list (`ports/rp2/boards/SPARKFUN_XRP_CONTROLLER/pins.csv`
and `mpconfigboard.h`) and the SparkFun KiCad header list in the V2 notes. Nothing ordered, no robot code changed.

## Agreed V3 change list (teacher, 2026-12-15)

1. **12 V power distribution on the board.** The battery (after its switch) wires straight into V3. V3 has screw-terminal
   outputs for the **MDD10A's power input** and the **9 V converter's input**. This replaces the hand-made splitter.
   Connector: **2-pin green PCB screw terminal, the same kind as on the MDD10A** (teacher's choice).
2. **Real 12 V battery gauge.** A resistor divider from V3's own 12 V input to an XRP analog pin. Because the battery now
   lands on the board, the gauge needs no extra wire.
3. ~~I2C connector~~ **dropped (teacher, 2026-12-15):** the XRP's own **Qwiic 0** socket is a free I2C bus (GP4/GP5),
   so I2C add-ons plug in there. Section 3 keeps the findings.

Everything else stays as on V2: U1 (2x20 on XRP J6/J7), U2 (1x5 on XRP J5 pads 16-20, encoders), CN1/CN2 encoders on GP12-15,
CN3 MDD10A socket on GP16-19, CN4 RGB OUT, CN5 AUX (GP20-23), CN6 ANALOG (changes, see below).
Not on V3 (not chosen this time): a "Motor Control 2" header for a second MDD10A. CN5 can still drive one (GP20-23), see the V2 notes.

## Decisions (teacher, 2026-12-15)

| # | Question | Decision |
|---|---|---|
| A | Fuse | **Yes: mini automotive blade fuse (ATM / "mini") in a PCB-mount holder** on V3's battery input |
| B | 12 V power LED | **Yes** |
| C | I2C connector | **No**: use the XRP's Qwiic 0 (section 3) |
| D | Gauge pin | **GP45** (left to Claude; reason in section 2) |
| E | Battery plug | **None needed**: the battery wires into a V3 screw terminal, same kind as the MDD10A output |
| F | MDD10A power terminal | On the MDD10A's **far end**, opposite its input header (CN3 side): the green 6-way block on the short edge, motor outputs on the outer positions, **power + / - in the middle** (read the + and - from the MDD10A's silkscreen when wiring). Placement on V3: section 1 |

Still to settle while laying out V3: the exact screw-terminal and fuse-holder parts (ratings below), and where the power
corner sits (1:1 print on the real robot).

## 1. Power distribution

```
TETRIX battery -> TETRIX power switch -> [J10 BATT IN] -> fuse F1 (mini blade) -> 12V net -+-> [J11 MDD10A POWER] -> MDD10A + / -
                                                                              +-> [J12 CONVERTER IN] -> 9 V converter -> XRP barrel jack
                                                                              +-> divider -> XRP GP45 (gauge)
                                                                              +-> R5 + D1 power LED
```

- **Connectors J10, J11, J12:** 2-pin PCB screw terminals, 5.0 / 5.08 mm pitch, through-hole, the MDD10A's kind. Pin 1 = **+12V**,
  pin 2 = **GND**, same order on all three, with large `+` / `-` silkscreen. Pick a part **rated at least 15 A** (check the
  datasheet: the cheap KF301-type blocks are rated anywhere from 10 to 16 A). J12 carries only the converter's current (~1-2 A)
  and could be a smaller terminal, but using one part for all three keeps ordering simple.
- **Current:** the MDD10A is 10 A continuous / 30 A peak per channel; two TETRIX motors stalling together can pull well over
  10 A for a moment. So the path **J10 -> F1 -> J11 must be short and fat**:
  - put J10 and J11 side by side (the battery current only crosses a few mm of copper);
  - +12V and GND as **copper pours on both layers**, stitched with several vias, no thin traces in that path
    (IPC-2221: 10 A on 1 oz outer copper needs a ~7 mm wide trace for a 10 C rise);
  - order the board with **2 oz copper** if JLCPCB/PCBWay's price is acceptable (it halves the width needed).
- **Ground:** the battery GND becomes the board GND, which is also the XRP's GND (through U1/U2) and the MDD10A logic GND
  (CN3 pin 5). That is already true today (converter and MDD10A share the battery's minus), so nothing new electrically, but
  **motor current must not flow through the XRP header pins**: the MDD10A's power minus goes through J11, not through CN3.
  Keep the heavy pour around J10/J11 and join it to the signal GND at one point near J10.
- **Wire:** battery to J10 and J11 to the MDD10A with 14-16 AWG (what's on the MDD10A today); J12 can be 18-20 AWG.
- **Fuse F1 (decision A):** a **PCB-mount mini blade (ATM) fuse holder**, through-hole, between J10 + and the 12V net.
  Example part: Keystone 3557-2 (check its current rating in the datasheet is at least the fuse's). Start with a **20 A**
  mini fuse (the wires and terminals are sized for it); a lower value (15 A) if the screw terminals chosen are rated lower.
  If the TETRIX switch lead already has its own fuse, V3's should be the same value or smaller so V3's blows first.
  The gauge and LED come after F1, so a blown fuse shows as "battery 0 V" in the app and the LED goes out: a quick check.
- **Power LED:** **D1** yellow (amber) LED (0805 or 3 mm) + **R5 2.2 k** (0805 is enough: ~5 mA, ~70 mW at 14.5 V) from the 12V net
  (after F1) to GND. Label `12V`. Lit = battery connected, switch on, fuse good.
- **No reverse-polarity protection** on the 12 V path (a diode would waste power at 10+ A). The screw terminals are not keyed:
  the `+` / `-` silkscreen and red/black wires are the protection. (Optional: a small Schottky diode in the gauge/LED branch
  only, so a reversed battery can't put negative volts on GP45.)
- **Not changed:** the converter still feeds the XRP's barrel jack (SparkFun: 11 V maximum, 4.8 V minimum; the jack has its own fuse unless the BYP jumper is closed, so keep the converter at 9 V, never 12 V straight in). (Feeding the XRP through header pin VIN instead was
  considered and left out: it bypasses parts of the XRP's input circuit we haven't checked in SparkFun's schematic.)
- **Placement (decision F):** the MDD10A's power terminal is on its far end, ~85 mm from V3's CN3 socket, so the J11 -> MDD10A
  pair is a short wire run (~10-15 cm) along or over the MDD10A, not a direct board-to-board joint. The battery lead also
  lands on V3. So:
  - V3's CN3 tab can't hold the terminals: it sits between the MDD10A's M1A/M1B and M2A/M2B test buttons and must stay small
    (as on V2). Put **J10, F1, J11 (and J12) together on the V3 body**, wire openings facing outward, screw heads up so they
    can be tightened with the boards mounted.
  - **Teacher's choice (2026-12-15): on the U2 edge** (the long edge opposite CN4/CN5/CN6). Proposed strip: bracket
    X -40 to +2, Y 7 to 23.4 (V2's U2 edge), i.e. the board grows ~16 mm over the XRP's J4/J5 side; wires leave toward the
    XRP's long edge; J11's lead runs outside the MDD10A's M2A/M2B button corner to its far-end terminal (~13-16 cm).
    Drawing: `V3_layout_sketch.svg`. **To check on the robot:** which XRP sockets sit under that strip (Qwiic 0, servo,
    Motor 3/4, line/distance plugs) and that they can still be reached or aren't needed.
  - Keep the 12 V corner away from U2/CN1/CN2 (encoder signals) and the XRP's USB end.
  - Route the J11 wires around the MDD10A's test buttons and PWR LED, not across them.
  - The board grows. Screw terminals are ~10 mm tall on top of V3 (board top at
  ~13 mm above the standoffs' tops), so check headroom under anything mounted above the bracket.

## 2. Battery gauge

- **Divider:** 12V net -> **R1 47 k** -> node -> **R2 10 k** -> GND, **C1 100 nF** across R2, node -> **GP45**.
  Ratio 10/57 = 0.1754. A full 12 V NiMH (about 14.5 V) gives 2.54 V; 12 V gives 2.11 V; well under 3.3 V.
  Draws ~0.25 mA while the switch is on (switched off = 0). Use 1 % resistors.
- **Pin choice:** the XRP's other analog pins are all taken: GP40-43 are its motor current sensors (MOTOR_L/3/4/R_CURRENT),
  GP46 is its own VIN sensor (BOARD_VIN_MEASURE). GP47 isn't brought out. So the gauge takes **GP45** (decision D),
  which today is CN6 ANALOG's pin 4 and the XRP's right line-sensor input (LINE_R).
- **Why GP45, not GP44** (electrically they're the same): taking the *last* pin leaves CN6 as GND, 3V3, GP44 with
  GP44 in the same place as on V2's CN6, so anything already wired to V2's GP44 pin moves over unchanged. And code
  that reads the left line sensor alone (GP44, LINE_L) still works.
- **CN6 on V3:** 1x3, **GND, 3V3, GP44**, label `ANALOG 3.3V` (was 1x4 with GP45). The line-follower sensor can't be used on a
  V3 TETRIX robot (it was already only an option there).
- GP45 reaches V3 through U1: U1 pad 24 = XRP J6 pad 9 = GP45 (already wired to CN6 on V2), so no header change.
- Volts in code: `raw / 65535 * 3.3 * 57 / 10` (= raw x 0.002871); calibrate once against a voltmeter like `BATT_VOLTS_PER_COUNT`.

## 3. I2C: not on V3 (use the XRP's Qwiic 0)

XRP I2C buses (MicroPython board file): **I2C0 = GP4 (SDA) / GP5 (SCL)**, **I2C1 = GP38 (SDA) / GP39 (SCL)**.
**SparkFun's XRP Controller hardware overview** (docs.sparkfun.com/SparkFun_XRP_Controller/hardware_overview/, read 2026-12-15)
settles which socket is which. The XRP has **two Qwiic sockets**:
- **Qwiic 0 = I2C0, GP4 / GP5**. Nothing else on the XRP uses those two pins.
- **Qwiic 1 = I2C1, GP38 / GP39**.
- Both buses already have **2.2 k pull-ups to 3.3 V on the XRP** (solder jumpers I2C0 / I2C1, closed by default).
- The page doesn't name the gyro's (LSM6DSO IMU, address 0x6B) bus. XRPLib opens it on I2C1, so Qwiic 0 is the bus away
  from the gyro.

What this means for V3: **the XRP already has a free I2C bus with its own Qwiic socket (Qwiic 0)**. A student can plug an I2C
add-on into Qwiic 0 today, on any robot, with no V3. So the I2C connector on V3 is only for a **0.1" pin header**
(servo-style or jumper-wire add-ons), or to have the socket on the top board where it's easier to reach.

**Decided 2026-12-15: no I2C on V3; use the XRP's Qwiic 0.** Check on a built robot that the Qwiic 0 socket can still
be reached with the adapter board fitted (if V3 grows over it, leave a gap or a cut-out there).

Options that were considered:
- **No I2C on V3:** use the XRP's Qwiic 0 socket and a Qwiic cable (or a Qwiic-to-pins cable). No board change.
- **GP4/GP5 header on V3 (default if wanted).** A new 1x3 male header **U3** into **XRP J5 pads 6, 7, 8** (GP4, GP5, GND;
  SparkFun chart pins 6-8), on the same row as U2 (pads 16-20), 25.4 mm closer to the USB end. It's the same bus as Qwiic 0,
  so the XRP socket and the V3 connector work together. Cost: V3 must reach 10 pitches further along the J5 row (or make U2
  one 1x15 header, pads 6-20, which also steadies the board).
- GP38/GP39 (XRP J4 pads 6-7, right outer row, near the USB end): same bus as Qwiic 1 and (per XRPLib) the gyro. Needs V3 to
  cover the right outer row too. Not recommended (a bad add-on could upset the gyro).
- GP20/GP21 on CN5 (I2C0 also works on these pins): no hardware change at all, but uses the AUX pins (and the second-MDD10A
  option). GP20/21 also drive the XRP's Motor 3 driver inputs, so Motor 3 would twitch with bus traffic. Fallback only.

V3 I2C parts it would have had (not used):
- **J13 Qwiic** (JST SH 4-pin, 1.0 mm, SMD): GND, 3V3, SDA, SCL (Qwiic order). Plug-and-play with SparkFun/Adafruit boards.
- **J14 0.1" 1x4 header** with the same signals, order **GND, 3V3, SDA, SCL** (like CN5/CN6: GND first), label `I2C 3.3V`.
- **No pull-ups on V3** for GP4/GP5: the XRP already has 2.2 k on that bus. (Only the GP20/21 fallback would need
  R3/R4 4.7 k to 3V3.)
- 3V3 comes from the XRP (U1 pad 32 = J6 pad 5, already used by CN5/CN6). Keep I2C add-ons small (sensors, a PCA9685's
  logic side); anything with motors needs its own power.

## V3 pin map (XRP side)

| XRP pin | XRP header / pad (SparkFun chart pin) | V3 part | Use on V3 | Change from V2 |
|---|---|---|---|---|
| GP12, GP13 | J5 16, 17 (16, 17) | U2 -> CN2 | Left encoder A, B | - |
| GP14, GP15 | J5 19, 20 (19, 20) | U2 -> CN1 | Right encoder A, B | - |
| GP16, GP17, GP18, GP19 | J6 20, 19, 17, 16 (21, 22, 24, 25) | U1 -> CN3 | MDD10A PWM1, DIR1, PWM2, DIR2 | - |
| GP20-GP23 | J6 15, 14, 12, J7 12 (26, 27, 29, 69) | U1 -> CN5 AUX | spare (shared with XRP Motor 3) | - |
| GP44 | J6 10 (31) | U1 -> CN6 | ANALOG | CN6 now 1x3 |
| **GP45** | J6 9 (32) | U1 -> divider | **Battery gauge** | was on CN6 |
| NEOPIXEL_OUT | J7 7 (74) | U1 -> CN4 | RGB OUT data | - |
| 5V | J7 6 (75) | U1 | encoders, CN4 | - |
| 3V3 | J6 5 (36) | U1 | CN5, CN6 | - |
| GND | J6 13/18, J7 8, J5 18 | U1, U2 | all, + 12 V battery minus | battery GND joins here |

New parts: J10 BATT IN, J11 MDD10A POWER, J12 CONVERTER IN (screw terminals), F1 mini blade fuse holder, D1 + R5 2.2 k 12 V LED
R1 47 k / R2 10 k / C1 100 nF (gauge).

Clashes checked:
- No XRP motor or servo port is touched by the new pins: the only new XRP pin is GP45 (LINE_R).
  Motor 3's pins (GP20-23) are unchanged on CN5, Motor 4 (GP2/3 encoder, GP10/11 drive) and servos (GP6-9) are not used.
- The 12 V net must stay well clear of the 3.3 V signal pins: >= 0.5 mm clearance on the 12V pour, and route the GP45 divider
  node from R1/R2 near U1, not from the terminals.

## Robot-code changes V3 will need (listed, not made)

- `robot/tetrix.py`: add `"V3"` to `BOARD_PINS` (encoders GP12-15, like V2) and to `BOARDS`; the error text names V3.
  (Not V3-specific, any robot: an optional `bot.i2c()` helper returning `machine.I2C(0, sda=Pin(4), scl=Pin(5))` for the Qwiic 0 socket.)
- `robot/tetrix_engine.py`: accept `"V3"` (board checks at lines ~440 and ~560, comments at ~59 and ~807); for V3 read the
  battery from **GP45** with the divider factor instead of `BATTERY_PIN = "BOARD_VIN_MEASURE"`, and send it as
  `BATT,<raw>,V3` (or send volts) so the laptop knows it's a real battery reading.
- `robot/encoder_test.py`, `robot/tetrix_match.py`: comments / board choice mention V3.
- `app/protocol.py`: `BATT_RANGE["V3"]` = a 12 V NiMH range (e.g. full ~14.0 V, empty ~11.0 V; confirm with the battery
  type), V3 **not** in `SUPPLY_BOARDS` (it's a real battery level), a volts-per-count for the divider.
- `app/field_app.py` (`BOARD_TEXT`), `app/links.py` (demo data, comments), `web/index.html` (Robot info board `<option>` list),
  `laptop/update_robot.py` (`--board` choices): add V3.
- Docs: README "Adapter boards", HANDOFF.

## Next steps

1. Pick the exact terminal and fuse-holder parts (ratings in section 1).
2. Make V3 in EasyEDA from a **copy** of the V2 files (V2 files stay as they are): add the parts above, move CN6 to 1x3,
   draw the power corner and pours, update silkscreen (`V3`, `+`/`-`, `BATT 12V`, `MDD10A PWR`, `9V CONV IN`).
3. Copper check of the export (as done for V2), DRC, then a 1:1 paper print on the real XRP + MDD10A + bracket (skipped
   for V2; more worth it here because of the terminals and wires).

## Assembled order at JLCPCB (planned 2026-12-15)

**JLCPCB, not PCBWay:** EasyEDA belongs to the same group as JLCPCB/LCSC. Every EasyEDA library part carries its LCSC number
("Supplier Part" attribute), and EasyEDA exports the BOM and pick-and-place (CPL) files in JLCPCB's format, or sends the whole
order with "Order at JLCPCB". With PCBWay the BOM would have to be made by hand.

### V3 parts list (LCSC numbers seen on jlcpcb.com part pages, 2026-12-15; check stock in the order's BOM check)

| Ref | Part | LCSC | Maker part | JLC class | Notes |
|---|---|---|---|---|---|
| R1 | 47 k 0805 1 % | C17713 | UNI-ROYAL 0805W8F4702T5E | Basic | gauge divider, top |
| R2 | 10 k 0805 1 % | C17414 | UNI-ROYAL 0805W8F1002T5E | Basic | gauge divider |
| R5 | 2.2 k 0805 1 % | C17520 | UNI-ROYAL 0805W8F2201T5E | Basic | LED resistor |
| C1 | 100 nF 0805 X7R 50 V | C49678 | YAGEO CC0805KRX7R9BB104 | Basic | across R2 |
| D1 | yellow (amber, 584-594 nm) LED 0805 | C2296 | KENTO KT-0805Y | Basic | 12 V power LED |
| J10, J11, J12 | 2-pin screw terminal 5.08 mm, green | **C8465** | Kangnex WJ500V-5.08-2P | Extended | 18 A, 14-30 AWG, standard compact block. (C415429 JILN JL500HH, 20 A, was dropped 2026-12-15: its body is far too long for the strip) |
| F1 | mini blade (ATM/APM) fuse holder, THT | **C142933** | Littelfuse 178.6764.0001 (MINI FL1 series) | Extended | fuses up to 30 A, 7.62 mm pin pitch. (C206907 Littelfuse 01530008Z, MINI 153-PC, is also a mini-blade holder but only rated **2-15 A**: dropped 2026-12-15, no headroom over a 15 A fuse) |
| U1 | 2x20 male header 2.54 | (C50980) | BOOMELE 2.54mm 2*20P | - | **bottom, hand-soldered, not in the JLCPCB order** (teacher 2026-12-15). Standard 2.5 mm plastic, as on V2 |
| U2 | 1x5 male header 2.54 | (C50951) | 2.54mm 1*5P straight | - | **bottom, hand-soldered, not in the order** |
| CN3 | 1x5 female socket, 8.5 mm | (C50950) | BOOMELE 2.54-1*5PFemale | - | **bottom, hand-soldered, not in the order**, into the MDD10A shroud |
| CN1, CN2 | 1x4 male header 2.54 | C2691448 | XFCN PZ254V-11-04P | Extended | top, encoders |
| CN5 | 1x6 male header 2.54 | C37208 | BOOMELE 2.54-1x6P | Extended | top, AUX |
| CN4, CN6 | 1x3 male header 2.54 | C49257 | BOOMELE 2.54-1*3P | Extended | top, RGB OUT and ANALOG |
| (fuse) | ATM mini blade fuse | not fitted by JLCPCB | e.g. Littelfuse 0297015 (15 A) / 0297020 (20 A) | - | buy locally (auto-parts store); LCSC has 15 A as C151095 |

Fuse value: with 20 A terminals and holder, start with **15 A** and go to 20 A only if it blows in normal driving.

### Assembly facts (JLCPCB help pages, 2026-12-15)

- All the connectors are through-hole: JLCPCB hand-solders them, about $3.58 per order + $0.0164 per joint, +1 day.
- **Economic PCBA** = one side only, 2-50 boards, setup ~$8 + stencil ~$1.5 + **$3.07 per Extended part type**.
- **Standard PCBA** = both sides, setup ~$51 double-sided + stencil ~$16 + $1.53 per part type + handling from ~$15.
- U1, U2 and CN3 point **down** (into the XRP and MDD10A), so they are bottom-side parts: having JLCPCB fit them makes the
  order **Standard, double-sided**. Rough extra fees for 10 boards: Economic ~$50, Standard ~$120, plus parts and PCBs either way.
- Files: Gerber, BOM (columns Comment, Designator, Footprint, LCSC part number) and CPL (Designator, Mid X, Mid Y, Layer,
  Rotation), all exported by EasyEDA Standard; or "Order at JLCPCB" from the PCB editor.

### Decision (teacher, 2026-12-15): Economic, one-sided assembly

JLCPCB fits only the **top-side** parts: R1, R2, R5, C1, D1, J10, J11, J12, F1, CN1, CN2, CN4, CN5, CN6 (Economic PCBA,
one side). The teacher solders **U1, U2 and CN3** (bottom, pointing down) by hand, as on V2. Their footprints stay exactly as on
V2 (top-side footprints, copper unchanged: nothing mirrored) and they carry no LCSC number, so EasyEDA leaves them out of the
assembly BOM. If JLCPCB's BOM page still lists them, set them to "Do not place".
Extended part types in the order: J10-12, F1, CN1/2, CN5, CN4/6 = **5** (x $3.07); R/C/LED are Basic.

## V3 PCB file and EasyEDA steps

`PCB_XRP-HAT-V3_from-Claude_2026-12-15.json`, made by `make_v3_pcb.py` from the routed V2 file (V2 files untouched).
Checked against V2: the only pad change is CN6 pin 4 (GP45) removed; the only track removed is GP45 (U1 pad 24 -> CN6);
U1 pad 24 keeps net GP45. LCSC numbers on CN1, CN2 (C2691448), CN4, CN6 (C49257), CN5 (C37208); none on U1, U2, CN3.
Outline (bracket mm): V2's plus the power strip X -44.6 .. +1.7, Y 6.0 .. 23.4 (46 x 17 mm) on the U2 edge.
The copper rectangle near CN4 is now on the top silkscreen.

**Teacher, in EasyEDA Standard (signed in):**
1. File > Open > EasyEDA Source, pick the V3 JSON; then File > Save As a new project "XRP-HAT-V3" (keeps V2 intact).
2. Title text: double-click "XRP Interface Board V2 11/19/2026" and change to **V3** and the date. (The script can't
   edit text: EasyEDA stores the letter shapes.) Remove the "IO45" leftover if any; CN6's labels become GND 3V3 IO44.
3. Place each new part: Library (Shift+F) > search the LCSC number > choose the result whose "LCSC/JLCPCB" number matches >
   Place, then set its designator:

   | Ref | LCSC | Pad nets (pad number: net) |
   |---|---|---|
   | J10 BATT | C8465 | 1: **VBAT_IN**, 2: GND |
   | F1 | C142933 | 1: VBAT_IN, 2: **+12V** (either way round: a fuse has no polarity) |
   | J11 MDD10A | C8465 | 1: +12V, 2: GND |
   | J12 CONV | C8465 | 1: +12V, 2: GND |
   | R1 47k | C17713 | 1: +12V, 2: GP45 |
   | R2 10k | C17414 | 1: GP45, 2: GND |
   | C1 100n | C49678 | 1: GP45, 2: GND |
   | R5 2.2k | C17520 | 1: +12V, 2: LED_A |
   | D1 yellow | C2296 | anode: LED_A, cathode: GND (check which pad the footprint marks as cathode) |

   Set a pad's net: click the pad, type the net in the Net box on the right. Ratlines then appear.
4. Placement:
   - J10, J11, J12 in a row along the strip's outer edge, **wire openings facing outward** (toward the XRP's long edge),
     J10 nearest the USB end; F1 next to J10, between J10 and J11 (blade upright, fuse pulled from above).
   - R2, C1 close to U1 pad 24 (GP45), R1 next to them; a thin +12V trace (0.3 mm) from the strip to R1.
   - D1 + R5 in the strip where the LED is visible; silk `12V`.
   - Silk: `BATT 12V`, `MDD10A PWR`, `9V CONV IN`, big `+` / `-` at every terminal, `FUSE 15A`.
5. Copper:
   - VBAT_IN and +12V: copper areas (fills), not thin tracks, on top **and** bottom, J10 -> F1 -> J11, with several vias
     stitching top to bottom; GND fill on both layers over the whole board, also under J10/J11.
   - J12's +12V: >= 1 mm track. Divider and LED: 0.3 mm.
   - At least 0.5 mm clearance from the 12 V copper to any 3.3 V / 5 V signal.
6. DRC (same rules as V2), then **File > Export > EasyEDA Source** and drop the JSON in `reference/` for Claude's copper
   and net check, before any order.

**Clearance under the strip:** the screw terminals' and fuse holder's leads stick out ~2-3 mm under V3, which sits ~11.5 mm
above the XRP. So only ~8.5 mm is left for anything plugged into the XRP under the strip, and those leads carry 12 V:
nothing metal on the XRP may touch them (check on the robot; a piece of Kapton tape under the strip is cheap insurance).

## Check of the routed export (2026-12-16)

File: `PCB_PCB_XRP-HAT-V3_from-Claude_2026-12-15_2026-12-16.json` (EasyEDA DRC 0 errors, nets 44/44, 17 parts).

- Every pad net matches the plan: J10 VBAT_IN/GND, F1 VBAT_IN/+12V, J11 and J12 +12V/GND, R5 +12V/LED_A,
  D1 LED_A (pad 1, anode, "+" mark) / GND (pad 2, cathode), R1 +12V/GP45, R2 and C1 GP45/GND.
- GP45 route: R1 pad 2 -> top track -> via -> bottom track -> via -> top track -> U1 pad 24 (GP45). Correct pin.
- Copper areas: bottom GND whole board (0.5 mm, direct); top +12V (0.5 mm, direct); top VBAT_IN (0.25 mm, direct).
- Vias 0.62 mm / 0.31 mm hole: within JLCPCB standard limits.
- To fix before ordering:
  1. Bottom GND fill comes to 0.26 mm from the board edge; set the area's "Copper to Board outline" to 0.5 mm.
  2. +12V copper narrows to about 2.7 mm under J12's GND pad and 3.8 mm into F1's lower pad (the whole
     MDD10A current). Drag the +12V area's bottom edge down toward U2 (EasyEDA keeps clearance) to roughly double it;
     2 oz copper at order time is a further option.
  3. Delete the empty leftover VBAT_IN area (gge8760, spoke, no fill).

### Rev 2 file (2026-12-16)

`PCB_XRP-HAT-V3_rev2_from-Claude_2026-12-16.json`, made from the routed export (script kept in the session scratchpad):
- CN4, CN5, CN6 pads changed to match CN1/CN2: 1.6 mm round pads, 0.91 mm holes, square pad 1 (GND) instead of
  2.0 x 3.0 mm ovals with a silk underline. Positions, nets and tracks unchanged.
- Empty leftover VBAT_IN area deleted.
- +12V area's bottom edge moved from y 3003.5 to 3016 (about 3.2 mm lower); needs Shift+B in EasyEDA.
- Still to do in EasyEDA: GND area "Copper to Board outline" 0.5 mm, Shift+B, DRC.

### Rev 3 file (2026-12-16)

`PCB_XRP-HAT-V3_rev3_from-Claude_2026-12-16.json`: rev 2 with the holes of CN1, CN2, CN4, CN5, CN6 widened from
0.91 mm to 1.0 mm (pads stay 1.6 mm round, 0.3 mm ring). All five are JLCPCB-fitted male headers (C2691448,
C37208, C49257); 1.0 mm is the usual hole for square 0.64 mm pins. U1, U2, CN3 unchanged (hand-soldered).

### Final routed board (2026-12-16)

`PCB_PCB_XRP-HAT-V3_rev3_from-Claude_2026-12-16.json` (exported 11:13): DRC 0, 17 parts, 14 with LCSC numbers
(U1, U2, CN3 none, hand-soldered). Fills rebuilt: bottom GND 0.5 mm from board edge; +12V top area now reaches
y 3016 (about 7 mm wide into F1's lower pad); VBAT_IN unchanged; empty leftover area gone. Ready for Gerber/BOM/CPL.
- 2026-12-16: power LED changed from green (C2297) to yellow/amber **C2296** (KENTO KT-0805Y, Basic, same footprint
  and polarity) so it can't be mistaken for a red, green or blue team colour. R5 stays 2.2 k (about 5 mA).
