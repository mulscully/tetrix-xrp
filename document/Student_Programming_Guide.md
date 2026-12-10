# TETRIX Robot: Student Programming Guide

Dec 1, 2026 · Louis Osinski

<!-- Copy of the Claude Doc https://claude.ai/artifact/A2dUgtZ514hEMpMBeDvYwm (rev 12). The doc is the original; this file is overwritten from it. -->

## Your file

All your robot code goes in one file, `tetrix_match.py`, and in two functions inside it:

| Function | When it runs | What you write in it |
| --- | --- | --- |
| `autonomous(bot)` | By itself at the start of the match, until autonomous time runs out | A list of moves: drive, turn, wait, move servos |
| `teleop(bot, pad)` | About 10 times a second while the driver drives | Read the gamepad (`pad`) and set the motors and servos |

The last line of the file, `run_match(autonomous, teleop, board="V2")`, belongs to your teacher. Don't change it: `board` tells the robot how it is wired, and a wrong value stops `bot.drive()` working.

You never need to open `tetrix_engine.py` or `tetrix.py`. They run the match, the Bluetooth link and the safety stops for you.

## From editing to driving

Edit in the XRP website, press Run, then hand the robot to the driver station.

1. Plug the robot into the laptop with USB and open [xrpcode.wpi.edu](https://xrpcode.wpi.edu) in Chrome. Connect to the robot.
2. Open your file:
   - **Signed out:** double-click `tetrix_match.py` in the file list.
   - **Signed in with Google:** your files are in Google Drive, in the `XRPCode` folder. Keep your own copy there.
3. Make your changes and press **RUN**. The Shell should end with `Waiting for START from the laptop`. If it shows an error instead, read the line number it gives, fix it and press RUN again.
4. Click **Disconnect** in the website. The robot can talk to only one thing at a time: the website or the driver station.
5. Start the driver station on the laptop, pick your robot, and press **START** on the gamepad.

Pressing RUN also makes your file the robot's power-on program. Whoever pressed RUN last decides what the robot runs, so check with your team before you press it.

If the website reopens a tab from an earlier session, close it and open the file again from the list. An old tab can show an old copy of your code.

## Matches on the field

For a match with up to three robots, your teacher runs the **field program** on one laptop. Your robot gets a spot: **Red**, **Blue** or **Green**.

1. Before the match, press **START** on your gamepad to claim a robot. The robot blinks and your gamepad rumbles, so check it's yours. Wrong robot? Press START again to move to the next free one.
2. Press **X** to choose how you drive: 1 one stick, 2 two-stick arcade, 3 tank. Your robot's panel on the screen shows your choice.
3. **BACK** lets go of your robot.
4. The teacher starts and stops the match. During the match, START and BACK on your gamepad do nothing, and X goes to your robot code like any other button.

## Your robot's light

The RGB light on the XRP board shows what the robot is doing. If your robot has an extra light plugged into the V2 board's **RGB OUT**, it shows the same thing.

| The light | What it means |
| --- | --- |
| Short orange blink every 2 seconds | The robot is on; no laptop is connected |
| Solid orange | Connected to a driver station, waiting for the match |
| Flashing orange | The match is running |
| Fast blue blinking | A laptop just connected, or someone pressed **I** to find the robot |
| Your team color (red, blue or green) | On the field: solid while waiting, flashing during the match, fast blinking when the robot is claimed or moved |

## Autonomous

`autonomous(bot)` is a list of moves that run one after another. The robot stops it when autonomous time runs out (20 seconds unless your teacher changes it), even in the middle of a move.

| Command | What it does | Example |
| --- | --- | --- |
| `bot.drive(feet, speed)` | Drive straight. Negative feet = backward | `bot.drive(2.0, 0.5)` |
| `bot.turn_gyro(degrees, speed)` | Turn in place. Positive = right, negative = left | `bot.turn_gyro(-90, 0.3)` |
| `bot.wait(seconds)` | Stop and wait | `bot.wait(1.5)` |
| `bot.servo(port).angle(degrees)` | Move the servo on port 1-4 to 0-180 degrees | `bot.servo(1).angle(90)` |
| `bot.stop()` | Stop both drive motors now | `bot.stop()` |

Speed goes from 0.0 to 1.0. Below about 0.25 the robot may not move.

`drive()` and `turn_gyro()` give up after a few seconds if the robot is stuck. They return `True` if they got there and `False` if they gave up:

```python
def autonomous(bot):
    if not bot.drive(3.0, 0.5):     # blocked?
        bot.drive(-0.5, 0.4)        # back up a little
    bot.turn_gyro(90, 0.3)
    bot.servo(1).angle(0)           # drop the game piece
    bot.wait(1)
```

## Teleop and the gamepad

The robot calls `teleop(bot, pad)` about 10 times a second during driver control. Each time, `pad` holds what the gamepad is doing right now. Your code reads `pad`, sets the motors and servos, and finishes. Then it runs again with fresh values.

If the laptop stops sending, the robot stops the drive motors and doesn't call `teleop` until the laptop is back.

| On the gamepad | In your code | Values |
| --- | --- | --- |
| Left stick | `pad.left_x`, `pad.left_y` | -1.0 to 1.0 |
| Right stick | `pad.right_x`, `pad.right_y` | -1.0 to 1.0 |
| Triggers (LT, RT) | `pad.left_trigger`, `pad.right_trigger` | 0.0 (released) to 1.0 (pulled) |
| A, B, X, Y | `pad.a`, `pad.b`, `pad.x`, `pad.y` | `True` while held |
| Bumpers (LB, RB) | `pad.left_bumper`, `pad.right_bumper` | `True` while held |
| D-pad | `pad.dpad_up`, `pad.dpad_down`, `pad.dpad_left`, `pad.dpad_right` | `True` while held |
| Clicking a stick down | `pad.left_stick`, `pad.right_stick` | `True` while held |
| START, BACK | Taken: they start and stop the match | Don't use them |

For sticks, `y` is positive when you push forward and `x` is positive when you push right.

`pad.was_pressed("x")` is `True` only once each time X goes down, even if you hold it. Use it for "press once to switch on, press again to switch off".

To see these names live, press **G** in the driver station. Each stick and button lights up under its name.

## Driving and servos

The starting code drives the way the driver picked on the driver station (the **Drive** setting, or **X** on the gamepad in the field program):

```python
def teleop(bot, pad):
    bot.drive_pad(pad)
```

| Drive setting | Forward and back | Turning |
| --- | --- | --- |
| 1 One stick | Left stick up/down | Left stick left/right |
| 2 Two-stick arcade | Left stick up/down | Right stick left/right |
| 3 Tank | Left stick = left wheels | Right stick = right wheels |

`pad.drive_mode` holds the choice (1, 2 or 3). Want your own driving instead? Replace `bot.drive_pad(pad)` with your own line, and the driver station's setting no longer matters:

| Command | What it does |
| --- | --- |
| `bot.arcade(forward, turn)` | One value for forward/backward, one for turning, each -1.0 to 1.0 |
| `bot.tank(left, right)` | Each side of the robot gets its own value, -1.0 to 1.0 |
| `bot.servo(port).angle(degrees)` | Move the servo on XRP servo port 1-4 to 0-180 degrees and hold it there |
| `bot.servo(port).off()` | Stop holding: the servo goes limp |

Tank drive instead of arcade: `bot.tank(pad.left_y, pad.right_y)`.

All servos go limp when the match is stopped. A servo holds its angle until your code gives it a new one.

## Examples

The first two go inside `teleop(bot, pad)`, under the driving line. The last two show the whole function.

**Two buttons, two positions.** A opens the claw, B closes it. The servo stays put in between.

```python
    if pad.a:
        bot.servo(1).angle(90)
    if pad.b:
        bot.servo(1).angle(0)
```

**Follow a trigger.** The more you pull RT, the further servo 2 turns.

```python
    bot.servo(2).angle(pad.right_trigger * 180)
```

**Slow mode.** Hold the left bumper to drive at 40% for careful lining up.

```python
def teleop(bot, pad):
    speed = 0.4 if pad.left_bumper else 1.0
    bot.arcade(pad.left_y * speed, pad.right_x * speed)
```

**Press once to toggle.** X switches the claw between open and closed. The variable lives outside `teleop` so it is remembered between calls, and `global` lets `teleop` change it.

```python
claw_open = False

def teleop(bot, pad):
    global claw_open
    bot.arcade(pad.left_y, pad.right_x)
    if pad.was_pressed("x"):
        claw_open = not claw_open
    bot.servo(1).angle(90 if claw_open else 0)
```

## Rules and when something goes wrong

- Keep `teleop` quick: no `bot.wait()`, `time.sleep()`, `bot.drive()`, `bot.turn_gyro()` or loops in it. They freeze the driver's controls.
- In `autonomous`, pause with `bot.wait()`, not `time.sleep()`. `bot.wait()` ends when time runs out; `time.sleep()` doesn't.
- No `while True` loops anywhere. The robot's own loop calls your code.
- Keep your code indented inside `autonomous()` or `teleop()`.
- Use `#` for comments. The XRP website can't show triple-quote comments.
- Keep the robot still for 2 seconds after switching it on, while the gyro calibrates.

| What you see | What to do |
| --- | --- |
| Driver station shows **ROBOT CODE ERROR** | Your code crashed and the robot stopped. Connect the website by USB, press RUN, start a match and read the error in the Shell. It gives the line number |
| RUN shows an error right away | A typo or wrong indent. Fix the line it names and press RUN again |
| Robot isn't in the driver station's list | Disconnect the website. Still missing? Press the USER button on the XRP board |
| Driver station says READY but START does nothing | The robot isn't running your program. Press its reset button, or press RUN in the website and disconnect |
| A stick drives the wrong way | Press **G** and check the stick's value. Pushing forward should be positive. If it is, swap or flip the values in your `bot.arcade(...)` line |
| `bot.drive()` doesn't move or stops at once | Ask your teacher to check the `board` setting on the last line |
