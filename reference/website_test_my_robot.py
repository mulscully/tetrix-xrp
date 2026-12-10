# =====================================================================
#  TETRIX ROBOT - tetrix_match.py  (YOUR robot code)
#
#  This is the file you edit. It has two parts:
#    autonomous(bot)   runs by itself at the start of the match
#    teleop(bot, pad)  runs while the driver drives with the gamepad
#
#  Press Run in the XRP website to load it. After that the robot runs it
#  every time it is switched on. Then close the website's connection and
#  connect the driver station laptop.
#
#  The match itself (timer, Bluetooth, safety stops, status light) is in
#  tetrix_engine.py. You don't need to open that file.
# =====================================================================

from tetrix_engine import run_match


# #####################################################################
# #######################  AUTONOMOUS  ################################
# #####################################################################
#
#  Runs by itself when the match starts. It is stopped automatically when
#  autonomous time runs out, even in the middle of a move.
#
#  COMMANDS (speed is 0.0 to 1.0; below about 0.25 the robot may not move):
#
#    bot.drive(feet, speed)        Drive straight. Negative feet = backward.
#                                  bot.drive(2.0, 0.5)  -> 2 feet forward at 50%
#                                  bot.drive(-1.0, 0.4) -> 1 foot backward at 40%
#
#    bot.turn_gyro(degrees, speed) Turn in place. Positive = right, negative = left.
#                                  bot.turn_gyro(90, 0.3)  -> right 90 degrees
#                                  bot.turn_gyro(-45, 0.3) -> left 45 degrees
#
#    bot.wait(seconds)             Stop and wait. bot.wait(1.5) -> wait 1.5 seconds
#                                  (use this, NOT time.sleep())
#
#    bot.servo(1).angle(90)        Move the servo on port 1 to 90 degrees (0-180)
#
#    bot.stop()                    Stop both drive motors right now.
#
#  drive() and turn_gyro() give up after a few seconds if the robot is
#  stuck. They return True if they got there and False if they gave up:
#      if not bot.drive(3.0, 0.5):
#          bot.drive(-0.5, 0.4)    # didn't make it - back up a little
# =====================================================================

def autonomous(bot):
    # ---- Example routine: replace these lines with your own ----
    bot.drive(1.0, 0.4)        # Forward 1 foot at 40% speed
    bot.turn_gyro(90, 0.3)     # Turn right 90 degrees
    bot.drive(1.0, 0.4)        # Forward 1 foot
    bot.turn_gyro(-90, 0.3)    # Turn left 90 degrees
    bot.drive(1.0, 0.4)        # Forward 1 foot


# #####################################################################
# #######################  TELEOP (driver control)  ###################
# #####################################################################
#
#  The robot calls teleop(bot, pad) about 10 times a second while the
#  driver drives. Each time, pad holds what the gamepad is doing RIGHT NOW.
#  Your code reads pad and sets the motors and servos, then finishes.
#
#  THE GAMEPAD (pad)
#    Sticks:   pad.left_x  pad.left_y  pad.right_x  pad.right_y
#              -1.0 to 1.0. y is + when pushed forward, x is + to the right.
#    Triggers: pad.left_trigger  pad.right_trigger     0.0 to 1.0
#    Buttons:  pad.a  pad.b  pad.x  pad.y  pad.left_bumper  pad.right_bumper
#              pad.dpad_up  pad.dpad_down  pad.dpad_left  pad.dpad_right
#              pad.left_stick  pad.right_stick   (click the stick down)
#              True while held down, False when not.
#    pad.was_pressed("x")  True only once each time X goes down
#                          (use it for "press once to switch on/off")
#    START and BACK start and stop the match - don't use them for mechanisms.
#
#  DRIVING
#    bot.arcade(forward, turn)     forward and turn are -1.0 to 1.0
#    bot.tank(left, right)         each side -1.0 to 1.0
#
#  SERVOS (XRP servo ports 1-4)
#    bot.servo(1).angle(90)        move to 90 degrees and hold (0-180)
#    bot.servo(1).off()            stop holding (the servo goes limp)
#
#  RULES FOR TELEOP
#  - Keep it quick: no bot.wait(), time.sleep(), bot.drive() or while loops
#    in teleop. They freeze the driver's controls.
#  - If your code has an error, the robot stops, the driver station shows
#    "ROBOT CODE ERROR", and the XRP website console shows the error.
#    Fix it and press Run again.
# =====================================================================

def teleop(bot, pad):
    # ---- Driving (you may change this) ----
    # Left stick forward/back, right stick turns.
    bot.arcade(pad.left_y, pad.right_x)
    # Tank drive instead? Use this line and delete the one above:
    #   bot.tank(pad.left_y, pad.right_y)

    # ---- Mechanisms: add your own below ----
    # Example: servo on port 1. A = open, B = close. It stays where it was
    # put until the other button is pressed.
    if pad.a:
        bot.servo(1).angle(120)
    if pad.b:
        bot.servo(1).angle(0)


# =====================================================================
#  RULES FOR THE WHOLE FILE
#  - Keep your code indented inside autonomous() or teleop().
#  - Use # for comments. Don't use triple-quote comments; the XRP website
#    can't show them.
# =====================================================================


# =====================================================================
#  TEACHER SETTING - STUDENTS: DO NOT CHANGE
#  board = which adapter board this robot has: "V1" (encoders on GP20-23)
#  or "V2" (encoders on GP12-15). A wrong value makes drive() stop working.
# =====================================================================
run_match(autonomous, teleop, board="V2")
