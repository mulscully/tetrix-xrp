# Electronics case for the TETRIX XRP robots: design notes

Started 2026-12-17. A 3D-printed case over the XRP Controller, the V3 adapter board, the Cytron MDD10A, the 9 V converter
and their wiring. No CAD yet: these notes are the requirements, the dimensions from the repo, a concept, and the measurements
still needed. Sources: `V3_board_notes.md`, `V2_board_layout_notes.md`, the routed V3 board
(`PCB_PCB_XRP-HAT-V3_rev3_from-Claude_2026-12-16.json`), the bracket STEP (`Mounting Bracket Pt.3.step`), README, HANDOFF.

All coordinates are **bracket coordinates in mm** (same frame as the V2/V3 notes): X along the long side (XRP's USB end at
negative X, MDD10A at positive X), Y across, Z up from the bottom of the bracket plate.

## 1. Requirements (teacher, 2026-12-17)

| # | Topic | Decision |
|---|---|---|
| 1 | Mounting | **Keep the printed bracket; the case is a cover that fastens to it.** The bracket keeps holding the boards and bolting to the TETRIX frame. |
| 2 | Openness | **Closed, with openings** for what students use every day; screw terminals and headers reached by taking the top off. |
| 3 | Printer | **Bambu Lab, PLA/PETG** (256 x 256 mm bed; check the model: an A1 mini has 180 x 180). |
| 4 | Style | **"Sci-fi armor" first** (angular panels, hex vents, team plate). The **"show-the-tech"** look (windows and labels on the parts) is liked too: plan it as a second top that fits the same shell. *(Read from "A first but I also like C"; correct this if it meant the clear lid.)* |
| 5 | Colour | Case body in a **neutral colour**; possibly **swappable tops** in red, green or blue to show the robot's field colour. |
| 6 | Light | An **opening for one RGB pixel** from the teacher's LED string (Amazon B06XD72LYM), cut from the string, wired to V3's **CN4 RGB OUT** and pushed through a hole in the case: **5 V WS2811, 12 mm hole** (section 5). |
| 7 | Filament | **PETG** for the body (teacher, 2026-12-17). Colour tops: PETG or PLA. |
| 8 | 9 V converter | **YRDZXG 45 W DC-DC converter**, 12/24 V in, 9 V 5 A out, DC 5521 (5.5 x 2.1 mm) barrel plug lead. Body **46 x 30 x 16 mm** (teacher). Mounted beside the MDD10A today; **can move** into the case. |

Must stay reachable **with the top on**: XRP USB-C, XRP power switch, the XRP's three buttons, the fuse (to look at; to swap
it the top may come off), the yellow 12 V LED and the XRP's status LED (to see), the RGB pixel (to see).
Reachable **with the top off**: J10/J11/J12 screw heads, F1, CN1/CN2 encoder plugs, CN4/CN5/CN6, Qwiic 0, MDD10A test buttons
and its motor terminal.

## 2. Dimensions from the repo

### Bracket (read from the STEP file, 2026-12-17)

- Plate: **X -64.1 to +92.0, Y 0 to 104.0**, 5 mm thick (Z 0-5), 3.8 mm hole grid (TETRIX-style, 8/16 mm staggered).
  Correction to `V3_layout_sketch.svg`: the plate is **not** centred on the boards. The boards use Y ~3-67, so there is a
  **free band about 37 mm wide at Y 67-104** along the whole length: room for the 9 V converter and wiring.
- Standoffs 8 mm OD, 10 mm tall (Z 5-15): XRP at X -56.52 / -7.62, Y 5.79 / 64.21; MDD10A at X 6.63 / 85.37, Y 7.06 / 62.94.
  One more small feature tops out at Z 15 around (33.9, 52.0), under the MDD10A: check what it is.
- Footprint fits a Bambu 256 mm bed with lots of margin (156 x 104).

### What the photo shows (DemoBot 1, V2 board, 2026-12-17)

- XRP, V2 board and MDD10A in a row on a red printed plate with rounded corners; the **converter sits on the plate past the
  MDD10A's motor terminal end**, its lead running back to the XRP's barrel jack. The plate there is longer than the
  Pt.3 STEP (question 1 in section 4).
- MDD10A far end: black screw blocks for M1A/M1B and M2A/M2B on the outer positions and a **green 2-way power block in the
  middle**; M1A/M1B and M2A/M2B indicator LEDs beside them. Two **100 uF 63 V capacitors** are the tallest parts on the
  MDD10A (about 13-16 mm; measure). Test buttons M1A/M1B are at the input (XRP) end.
- Wires are loose loops today: motor leads from the far end go out to both sides; the encoder cables (DuPont plugs on CN1/CN2)
  stand up ~20 mm and arch over the MDD10A. The case's cable channels and side slots should replace those loops.
- XRP: two white JST sockets on its long edge (likely servo/Qwiic: identify) and the barrel jack at the USB-end corner.

### Boards and heights

| Item | X | Y | Z (top) | Note |
|---|---|---|---|---|
| XRP Controller | -59.06 .. -5.09 | 3.25 .. 66.75 | board top 16.6 | its USB end is 5 mm inside the plate edge |
| MDD10A | 3.75 .. 88.25 | 4.0 .. 66.0 | board top 16.6 | 6-way motor/power terminal on the far (X +88) end |
| V3 board | -44.6 .. +8.8 | 6.0 .. 57.7 | underside 28.1, top 29.7 | rests on the MDD10A shroud (11.5 mm) |
| Screw terminals J10/J11/J12 | -36.5 / -3.2 / -14.4 | 15.6 | ~40 | wire openings face **-Y** (toward the plate's Y 0 edge) |
| Fuse F1 (holder + mini blade) | -24.5 | 13.5 | **measure** | blade pulled straight up |
| 12 V LED D1 (yellow) | -40.1 | 23.1 | ~30.5 | |
| CN1 / CN2 encoder headers | -5.7 / -28.1 | ~35 | ~38 + plug + cable bend | cables plug in from above |
| CN4 RGB OUT / CN6 / CN5 | -36.1 / -25.3 / -10.9 | 54.4 | ~38 | |
| CN3 into MDD10A shroud | 6.3 | 30-40 | under V3 | |

### XRP parts at the USB end (from SparkFun's KiCad layout, mapped onto the bracket)

| Part | X | Y | Note |
|---|---|---|---|
| USB-C | -59 (edge) | 35.0 | faces -X |
| Barrel jack (9 V in) | -59 (edge) | 54.1 | faces -X; a straight plug sticks out well past the plate edge |
| Power switch | -55.9 | 17.9 | at the edge, 3 mm in |
| Three buttons | about -59 .. -51 | about 11.5 | top-pressed; V3's strip stops at X -44.6, so they are uncovered |
| Status RGB LED | **measure** | **measure** | under or beside V3? |
| Qwiic 0 socket | **measure** | **measure** | may be under V3's power strip |

Heights: the tallest things inside are the encoder plugs and their cables (top of V3 29.7 + 8.5 mm pins + plug housing,
then the cable must bend), the screw-terminal wires and the fuse. **First guess for the inside of the top: Z ~60**
(about 55 mm above the plate). To be fixed by measurement.

## 3. Concept: "armor shell + swappable top"

Three printed parts plus small parts, all fitting the Bambu bed:

1. **Shell (neutral PETG).** Four walls that sit on the bracket plate's top surface, bolted through the plate's existing
   3.8 mm grid holes with the same TETRIX screws and kep nuts (no new holes in the bracket). Walls 2.4-3 mm, chamfered
   armor-style corners, hex vent panels on the MDD10A end. The shell is about the plate's size, with two **bulges**:
   - **USB-end bay (-X):** the wall stands ~15 mm beyond the plate edge so the USB-C cable and a **right-angle barrel plug**
     fit inside. USB-C opening in that wall (about 14 x 9 mm, sized for a cable's overmold); slot for the power switch;
     a recess in the top over the three buttons so a finger (or a pen tip) reaches them.
   - **Wire bay (-Y, X -45 .. +5):** the terminals' wire openings are only ~11 mm from the plate's Y 0 edge, too tight for
     14-16 AWG wire to bend. The wall bulges out ~12 mm along the power strip, with a grommet slot for the battery lead
     and a channel inside that carries J11's pair to the MDD10A's far-end terminal (outside the MDD10A test-button corner).
2. **Converter bay (in the free Y 67-104 band).** A printed cradle (46 x 30 x 16 mm body + 0.4 mm clearance, a snap-over
   strap so it lifts out) on the shell floor for the 9 V converter, standing on its long edge if the band is tight (16 mm wide),
   near the barrel jack end; J12's pair runs round the USB end to it, its output goes to the barrel jack with a right-angle plug.
   Most open space and airflow in the case: vents above it.
3. **Top (swappable).** The "chest plate": raised hex armor panels, "MPRobotics 1168" plate and team logo, held on with
   **6 x 3 mm magnets** (4-6 pressed into the shell rim and the top) plus two locating pins, so tops swap in seconds and no tools
   are needed to reach the terminals. Print one neutral top, then red / green / blue tops (PLA is fine) as wanted.
   Openings in every top: fuse window (fuse visible, value readable), 12 V LED light pipe, XRP status LED light pipe,
   button recess, hex vents over the MDD10A.
   Second top style later: **"show-the-tech"**, the same outline with a window (clear PETG or a cut acrylic sheet) and
   printed labels pointing at the XRP, V3, MDD10A, fuse and 12 V terminals.

**RGB pixel:** the hole goes in the **shell, not the swappable top** (e.g. a raised fin on the shell above CN4, or the front
wall), so swapping tops never pulls on the LED wire. The pixel's three wires (5V, DATA, GND) plug into CN4 with a 1x3 female
housing (DuPont), order GND / 5V / DATA as on the V3 silkscreen. A second hole on the opposite side is easy to add if the
string allows two pixels (set `RGB_OUT_LEDS = 2`). If a pixel in the top is wanted after all, give it a plug at the top so the
top lifts off cleanly.

**Wire exits:** battery in (wire bay, -Y); motor power out of the MDD10A terminal (slot in the +X wall); encoder cables (slot
on whichever side the motors are: **ask/measure**); USB-C (USB-end wall). Spare CN5/CN6/Qwiic leads use a knock-out slot.

**Print settings to start from (Bambu, PETG):** 0.2 mm layers, 4 walls, 20-25 % gyroid; 0.25-0.3 mm clearance on fits;
6.2 mm holes for 6 x 3 mm magnets (press fit, glue if loose); M3 heat-set inserts where screws go into plastic; shell printed
open side up, top printed outer face down (textured PEI gives the armor a nice finish).

## 4. Open questions for the teacher

1. **Which bracket is current?** The photo (section 2a) shows a plate that runs well past the MDD10A's motor terminal, with the
   converter on that extension; `Mounting Bracket Pt.3.step` ends 4 mm past the MDD10A. A newer bracket file would replace
   the plate numbers in section 2.
2. **Which side do the drive motors and their encoder cables come from?** Sets where the encoder and motor-power slots go.
3. Is the case only for V3 robots, or should one shell also fit the V2 / V1 boards (no power strip, different wiring)?
4. The TETRIX frame above the bracket: how much height is free above the boards (sets the top's height and the RGB fin)?
5. RGB pixel: one, or one on each side? In the shell (suggested) or in the top? (5 V WS2811, 12 mm hole: section 5.)
6. Mini-blade fuse: change it with the top off (simplest) or through a small door in the top?

## 5. RGB pixel string (Amazon B06XD72LYM)

From the listing text the teacher pasted (2026-12-17):
- **WS2811 pixels, DC 5 V**: right for CN4 (5 V, GND, DATA from the XRP's NeoPixel chain). No 12 V problem.
- **0.3 W per pixel** (about 60 mA at full white): one or two pixels are well within what CN4's 5 V can give.
- F8 (8 mm) RGB LED sealed in a silicone housing (IP68), made for a **12 mm drilled hole**.
- Pixels every **10 cm** on the string; each can be cut off. Ends have 3-pin JST-SM plugs plus extra power/ground wires.

For the case:
- **Hole: 12 mm nominal.** Printed holes come out a little small, so draw it at **12.2 mm** and print a small **test plate**
  first: holes of 12.0 / 12.2 / 12.4 mm in 1.5, 2 and 3 mm thick plastic, and keep the one where the pixel clicks in and holds.
  The wall (or fin) around the hole gets that thickness.
- **Lead to CN4:** cut a pixel with as much of its 10 cm wire as possible on the input side (the side the arrow on the
  housing points away from, or the "DIN" end), and crimp a 1x3 female DuPont housing in V3's order **GND, 5V, DATA**.
  Check the wire colours on the string with a meter or the string's JST plug label (they vary between batches); DATA must go
  in at the pixel's input end or it won't light.
- **Two pixels** (one each side of the case): keep two neighbouring pixels joined (10 cm apart) and set `RGB_OUT_LEDS = 2`
  in `tetrix_engine.py`.
- **Colour order:** WS2811 strings are often RGB instead of the XRP LED's GRB. If the pixel shows red where it should be
  green, the code needs a colour-order swap for the RGB OUT pixels (a small robot-code change, not made yet).

## 6. Measurements the teacher still has to take

On a robot with a V2 (or a printed V3 paper template) fitted, calipers and a ruler:

1. **9 V converter** (size known: 46 x 30 x 16): its mounting ear / clip and screw hole, which ends its input wires and
   barrel-plug lead leave from; the barrel plug's length (straight) and whether a right-angle 5521 plug is on hand.
2. **Height:** top of the tallest thing inside: encoder plugs with the cables bent over; the fuse in its holder (F1 arrives
   on V3; until then, a datasheet height); MDD10A's tallest part (capacitors / terminal block).
3. **Free height above the bracket** under any TETRIX part mounted over the electronics.
4. **XRP status LED** and **Qwiic 0** positions, and whether either sits under V3's power strip.
5. **XRP buttons:** which three, their exact positions, and how tall the button caps are.
6. **Power switch:** slide direction and how far it sticks out past the board edge.
7. **MDD10A far end:** height of the 6-way terminal, where its screws face, and the test buttons / PWR LED positions.
8. **RGB pixel** (section 5): housing length behind the 12 mm hole, wire colours, which end is the input.
9. **Bracket on the robot:** which grid holes are already used by the TETRIX screws, and which plate edges touch the TETRIX
   frame (no shell wall can go there).
10. **Cable routes:** where the battery lead, motor wires and encoder cables come from (photo from above is perfect).
11. Which Bambu printer (bed size), and whether an AMS is available (multi-colour logo on the top).

## 7. Next steps

1. Teacher answers section 4 and takes the section 6 measurements (photos with a ruler in frame help a lot).
2. Claude updates these notes and draws a 2D layout of the shell, bays and openings over the bracket (like the V3 sketch).
3. CAD: shell and one neutral top first, printed and test-fitted on DemoBot 1 (V2 board) with a paper V3 strip; then the colour
   tops, the RGB fin and the show-the-tech top.
