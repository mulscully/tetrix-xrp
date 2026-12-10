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

## Adapter boards

TETRIX robots connect the XRP to an MDD10A motor driver and the TorqueNADO motor encoders through our own adapter board.

![V2 board (left) and V1 board (right)](document/images/v1_v2_boards.jpg)

- **V1** ("XRP Interface Board V0.9a", right): encoders on GP20-23, a cable from CN3 to the MDD10A. Choose **Board: V1** in Robot info. Motor 3 can't be used on these robots: its pins carry the encoders.
- **V2** (left, arrived 2026-12-01): encoders on GP12-15 through a second header (U2); CN3 is a socket that plugs straight into the MDD10A. Extra connectors: CN4 (RGB OUT, for an LED strip that copies the status light), CN5 (GND, 3V3, IO20-23; these pins are shared with the XRP's Motor 3 port) and CN6 (GND, 3V3, IO44, IO45; 3.3 V only). Choose **Board: V2** in Robot info.
- A stock XRP kit robot needs no adapter board: **Board: XRP**.

The board is set per robot in **Robot info** (on the student page or in MPRobotics GameField) and saved on the robot. Details: [`reference/V2_board_layout_notes.md`](reference/V2_board_layout_notes.md); schematic: [`reference/XRP-AdapterV2.pdf`](reference/XRP-AdapterV2.pdf).

**Ordering boards:** Gerber files and an ordering guide are coming in a `hardware/` folder.

## Repository

| Folder | What's in it |
|---|---|
| `robot/` | Robot code (copied to the robot) |
| `web/` | Student web page (published automatically to GitHub Pages) |
| `app/` | MPRobotics GameField source and build script |
| `laptop/` | Robot update tool (`update_robot.py`) |
| `document/` | Work summary and pictures |
| `reference/` | Board notes and datasheets |
| `HANDOFF.md` | Detailed project notes and status |

## MPRobotics GameField (Windows)

**Install:** download `MPRobotics-GameField-<version>-windows.zip` from the [latest release](https://github.com/mulscully/tetrix-xrp/releases/latest), unzip it anywhere (Desktop, USB stick, `C:\Robotics`), and double-click `MPRobotics GameField.exe`. No Python needed. The first time, Windows may say "Windows protected your PC": click **More info**, then **Run anyway**. Turn Bluetooth on, and plug Xbox controllers in by USB (or use an Xbox Wireless Adapter).

**Try it without robots:** double-click `MPRobotics GameField (demo).bat` for pretend robots and controllers.

**Field mode: a match for up to 3 robots**
1. Switch the robots on and keep them still for 2 seconds. They appear in the Robots list.
2. Drag each robot onto **Red**, **Blue** or **Green**. Its status light turns that color.
3. Drag a controller (or the Keyboard) onto each spot's Controller slot. Double-click a controller to make it rumble, or a robot to make it blink.
4. Pick each spot's drive style: 1 one stick, 2 two-stick arcade, 3 tank.
5. **Match > Autonomous settings** sets the length of autonomous, or turns it off.
6. **Start match** (F5) starts every robot at once; **Stop match** (F6) stops them all.

Drop onto a taken slot to swap the two; drag back to its list to take it off the field. Nothing can be moved during a match.

**Practice mode: one robot.** Choose **Practice mode** at the top right. Then **Test autonomous** (F7) runs only the autonomous and stops by itself, **Drive** (F8) goes straight to driver control, and **Full match** runs both.

**Also in the menus:** Robot info (nickname, board, power input, saved on the robot), the controller test, saved field layouts, and **Diagnostics > USB robot check**, which says in plain words what's wrong with a robot on USB.

**Robot status light**

| Light | Meaning |
| --- | --- |
| Short orange blip every 2 s | On, no laptop connected |
| Solid orange (or the spot's color) | Connected, waiting for the match |
| Flashing | Match running |
| Fast blue blinking | A laptop just connected, or asked it to identify itself |

**Troubleshooting**
- **Robot missing from the list:** close the XRP website and any other laptop connected to it (a robot talks to one thing at a time), or press the XRP's **USER** button.
- **Servos or motors don't move:** the robot's battery switch must be on; the USB cable alone doesn't power them.
- **"ROBOT CODE ERROR":** the student code crashed and the robot stopped. Open `tetrix_match.py` in the XRP website to see the error, fix it, and press Run.
