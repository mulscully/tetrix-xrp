# =====================================================================
#  ENCODER TEST - run this from the XRP website or over USB.
#  Keep the robot still for 2 seconds while the gyro calibrates, then
#  turn each wheel BY HAND. The motors never run.
#
#  What you should see:
#    Turn the LEFT wheel forward   -> Left count goes UP, Right stays put
#    Turn the LEFT wheel backward  -> Left count goes DOWN
#    Same for the RIGHT wheel and the Right count
#    One full wheel turn           -> about 370 counts
#  If a count goes the wrong way, the A and B wires for that side are swapped.
#  If a count never changes, check that side's A wire and the encoder power.
# =====================================================================

from tetrix import TetrixBot
import time

BOARD = "V2"        # "V1" = encoders on GP20-23, "V2" = encoders on GP12-15
TEST_SECONDS = 60

bot = TetrixBot(BOARD)   # prints which pins it is using
bot.stop()
print("Turn the wheels by hand. Test runs for", TEST_SECONDS, "seconds.")

start = time.ticks_ms()
last = None
while time.ticks_diff(time.ticks_ms(), start) < TEST_SECONDS * 1000:
    now = (bot.left_ticks, bot.right_ticks)
    if now != last:
        print("Left: %6d    Right: %6d" % now)
        last = now
    time.sleep(0.2)

bot.stop()
print("Encoder test done.")
