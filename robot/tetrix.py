from machine import Pin, PWM
from XRPLib.imu import IMU
import time

# Encoder pins (A, B) for each wiring version of the adapter board.
#   V1: encoders on GP20-23 (these pins are shared with the XRP's Motor 3 port)
#   V2: encoders on GP12-15 (free pins, nothing else on the XRP uses them)
# The motor driver (MDD10A) is on GP16-19 on both.
BOARD_PINS = {
    "V1": {"left_encoder": (20, 21), "right_encoder": (22, 23)},
    "V2": {"left_encoder": (12, 13), "right_encoder": (14, 15)},
}
# "XRP" = a stock XRP robot kit: its own small motors on the Motor L and Motor R
# ports, driven and counted through XRPLib (no MDD10A, no adapter board).
BOARDS = ("V1", "V2", "XRP")


# XRP servo ports. The board names them SERVO_1..SERVO_4; the numbers are a
# fallback read from the XRP firmware (S1-S4 = GPIO 6, 9, 7, 8).
SERVO_FALLBACK_GPIO = {1: 6, 2: 9, 3: 7, 4: 8}


class Servo:
    # A hobby servo on one of the XRP's servo ports (50 Hz pulses,
    # 0.5 ms = 0 degrees ... 2.3 ms = 180 degrees, the same as XRPLib).
    #   servo.angle(90)        go to 90 degrees and hold there
    #   servo.limits(20, 160)  never go past 20 or 160 degrees (until limits() changes them)
    #   servo.start(90)        go to 90 - but only if it hasn't been moved yet this match
    #   servo.toggle(40, 110)  go to 40, or to 110 if it is at 40 already
    #   servo.nudge(3)         move 3 degrees from where it is (-3 = the other way)
    #   servo.off()            stop holding (the servo goes limp)
    # A CONTINUOUS servo turns round and round; the same signal sets its speed instead:
    #   servo.continuous(92)   it is continuous, and stops at 92 (find it with Try it)
    #   servo.spin(80)         spin at 80% one way (-80 = the other way)
    #   servo.stop()           stop spinning
    #   servo.toggle_spin(60)  start spinning at 60%, or stop if it is spinning
    #   servo.spin_with(pad.right_y, 100)  the stick sets the speed (stops when let go)
    def __init__(self, port):
        self.port = port
        pin = getattr(Pin.board, "SERVO_%d" % port, None)
        if pin is None:
            pin = Pin(SERVO_FALLBACK_GPIO[port])
        self._pwm = PWM(pin)
        self._pwm.freq(50)
        self._pwm.duty_ns(0)          # off until angle() is called
        self._angle = None
        self._lo, self._hi = 0, 180
        self._stop, self._speed, self._stick, self._cont = 90, 0, False, False

    def angle(self, degrees):
        # Move to `degrees` (0 to 180, kept inside limits()) and hold there.
        degrees = max(self._lo, min(self._hi, degrees))
        if degrees != self._angle:    # teleop calls this ~10 times a second
            self._pwm.duty_ns(int(500000 + degrees * 10000))
            self._angle = degrees

    def limits(self, low, high):
        # The servo never goes below `low` or above `high` degrees from now on.
        low, high = max(0, min(low, high)), min(180, max(low, high))
        self._lo, self._hi = low, high
        if self._angle is not None and not low <= self._angle <= high:
            self.angle(self._angle)       # outside the new limits: move inside

    def start(self, degrees):
        # Go to `degrees` only if the servo hasn't been moved yet this match
        # (in teleop: its starting position, without undoing what autonomous did).
        if self._angle is None:
            self.angle(degrees)

    def toggle(self, a, b):
        # Switch between two angles: to `b` if it is at `a` now, otherwise to `a`.
        a_here = max(self._lo, min(self._hi, a))
        if self._angle is not None and abs(self._angle - a_here) < 1:
            self.angle(b)
        else:
            self.angle(a)

    def nudge(self, step):
        # Move `step` degrees from where it is (from 90 if it hasn't been moved yet).
        here = 90 if self._angle is None else self._angle
        self.angle(here + step)

    def where(self):
        # The angle it was last sent to, or None if it is limp.
        return self._angle

    def off(self):
        # Stop sending pulses: the servo stops holding its position (a continuous one stops).
        self._pwm.duty_ns(0)
        self._angle = None
        self._speed = 0

    # --- continuous servos ---
    def continuous(self, stop=90):
        # This servo spins: `stop` is the setting where it stands still (about 90).
        self._cont = True
        self._stop = max(0, min(180, stop))
        self._lo, self._hi = 0, 180

    def spin(self, percent):
        # Spin at `percent` of full speed: 100 one way, -100 the other, 0 = stop.
        percent = max(-100, min(100, percent))
        self._speed = percent
        self.angle(self._stop + percent * 0.9)

    def stop(self):
        self.spin(0)

    def toggle_spin(self, percent):
        # Start spinning at `percent`, or stop if it is spinning already.
        if self._speed:
            self.stop()
        else:
            self.spin(percent)

    def spin_with(self, value, top=100):
        # A stick or trigger (-1 to 1) sets the speed, up to `top` percent. When it is
        # let go the servo stops, and buttons can control it again.
        if abs(value) > 0.08:
            self.spin(value * top)
            self._stick = True
        elif self._stick:
            self.stop()
            self._stick = False


class AuxMotor:
    # A small motor on the XRP's Motor 3 or Motor 4 port (an arm, an intake, a lift).
    #   motor.run(60)          run at 60% one way (-60 = the other way)
    #   motor.stop()           stop (it brakes)
    #   motor.toggle_run(60)   start at 60%, or stop if it is running
    #   motor.run_with(pad.right_y, 100)  a stick or trigger sets the speed (stops when let go)
    #   motor.position()       how far it has turned, in turns (motors with an encoder)
    def __init__(self, port):
        from XRPLib.encoded_motor import EncodedMotor
        self._m = EncodedMotor.get_default_encoded_motor(index=port)
        try:
            self._m.set_zero_effort_behavior(True)   # brake when stopped: an arm holds better
        except Exception:
            pass
        self._speed, self._stick = 0, False
        self._m.set_effort(0)

    def run(self, percent):
        percent = max(-100, min(100, percent))
        self._speed = percent
        self._m.set_effort(percent / 100)

    def stop(self):
        self.run(0)

    def toggle_run(self, percent):
        if self._speed:
            self.stop()
        else:
            self.run(percent)

    def run_with(self, value, top=100):
        if abs(value) > 0.08:
            self.run(value * top)
            self._stick = True
        elif self._stick:
            self.stop()
            self._stick = False

    def position(self):
        try:
            return self._m.get_position()
        except Exception:
            return 0


class TetrixBot:
    # A controller class for a TETRIX MAX robot using an XRP (Raspberry Pi Pico),
    # an MDD10A Motor Driver, and TorqueNADO motors with encoders.
    # With board="XRP" the same commands drive a stock XRP kit robot instead.
    #
    # CHANGES from the previous version (everything else is unchanged):
    # * drive() and turn_gyro() now have a time limit, so a stuck or slipping
    # robot can never trap the program in an endless loop.
    # * set_deadline() / clear_deadline() let main.py put a hard end time on
    # the whole autonomous period (any move still running stops at the bell).
    # * drive_manual() is included for joystick (teleop) driving.
    # * drive() and turn_gyro() return True if they reached the target and
    # False if they ran out of time.
    # * wait(seconds) pauses like time.sleep() but stops at the deadline.
    # * abort_check lets the match program end autonomous early (match reset).

    def __init__(self, board="V2"):
        # board: which adapter-board wiring this robot has.
        #   TetrixBot() or TetrixBot("V2") -> V2 board, encoders on GP12-15 (the default
        #                                     since 2026-12-01, when the V2 board was proven)
        #   TetrixBot("V1")                -> V1 board, encoders on GP20-23
        #   TetrixBot("XRP")               -> a stock XRP kit (its own motors, through XRPLib)
        self.board = str(board).upper()
        if self.board not in BOARDS:
            raise ValueError("Unknown board %r - use 'V1', 'V2' or 'XRP'" % (board,))
        self.is_xrp = self.board == "XRP"
        if self.is_xrp:
            print("SYSTEM: Board XRP - stock XRP motors on Motor L / Motor R")
        else:
            pins = BOARD_PINS[self.board]
            self.left_encoder_pins = pins["left_encoder"]
            self.right_encoder_pins = pins["right_encoder"]
            print("SYSTEM: Board", self.board, "- encoders left", self.left_encoder_pins,
                  "right", self.right_encoder_pins)

        # --- 1. MECHANICAL CALIBRATION ---
        # Adjust these if you change wheel sizes or motor gear ratios
        if self.is_xrp:
            self.TICKS_PER_REV = 585              # XRPLib: 12 counts x 48.75:1 gearbox
            self.WHEEL_DIAMETER_IN = 6.0 / 2.54   # XRP wheels are 6 cm
        else:
            self.TICKS_PER_REV = 370      # Number of encoder pulses for 1 full wheel spin
            self.WHEEL_DIAMETER_IN = 4.0  # Physical diameter of TETRIX wheels
        self.CIRCUMFERENCE_IN = self.WHEEL_DIAMETER_IN * 3.14159

        # Calculate how many encoder pulses happen in one foot of travel
        self.TICKS_PER_FOOT = (self.TICKS_PER_REV / self.CIRCUMFERENCE_IN) * 12
        # Encoder counts to cut the motors early, so the robot rolls to a stop on target
        self.STOP_EARLY_TICKS = 0
        if self.is_xrp:
            # Measured on XRP-313a5 (2026-11-30): 991 counts = 12.25 in on the ruler,
            # so a real foot is ~971 counts (the wheels are ~5.84 cm, not 6), and it
            # rolled ~46 counts past the cut-off.
            self.TICKS_PER_FOOT = 971
            self.STOP_EARLY_TICKS = 40

        # --- 2. CONTROL SYSTEM GAINS (PID) ---
        self.KP = 0.005       # Speed scaling: how much to slow down as we reach a distance
        self.GYRO_KP = 0.012  # Turn scaling: how much to slow down as we reach an angle
        self.STR_KP = 0.02    # Straight-line correction: how hard to fight to stay at 0 degrees
        self.MIN_SPEED = 0.25 # Minimum PWM power to overcome TETRIX gear friction
        if self.is_xrp:
            # Same slow-down per foot as TETRIX: an XRP foot has ~971 counts, not ~353
            self.KP = 0.005 * 353 / self.TICKS_PER_FOOT
            # The small XRP motors can't spin the robot in place at 25% (turns stalled
            # at 74-86 degrees, 2026-11-30), so they get a higher floor.
            self.MIN_SPEED = 0.35

        # Counter variables to track distance (TETRIX boards; XRP reads XRPLib's)
        self.left_ticks = 0
        self.right_ticks = 0

        # Servos on the XRP's servo ports, and motors on its Motor 3/4 ports,
        # created the first time they are used
        self._servos = {}
        self._aux = {}

        if self.is_xrp:
            # --- 3+4. STOCK XRP: motors and encoders through XRPLib ---
            # XRPLib already flips the left motor, so + effort = forward on both sides
            from XRPLib.encoded_motor import EncodedMotor
            self._xrp_left = EncodedMotor.get_default_encoded_motor(index=1)
            self._xrp_right = EncodedMotor.get_default_encoded_motor(index=2)
            # Brake at zero instead of coasting: without it drive(1.0) went ~9% long
            self._xrp_left.set_zero_effort_behavior(True)
            self._xrp_right.set_zero_effort_behavior(True)
            self.stop()
            self.reset_ticks()
        else:
            self._setup_tetrix_hardware()

        # --- 5. TIME LIMITS ---
        # Optional hard end time (set by set_deadline). None = no limit.
        self._deadline = None
        # Optional function checked during every move. If it returns True,
        # the move ends now and the rest of autonomous is skipped (match reset).
        self.abort_check = None

        # --- 6. IMU / GYRO SETUP ---
        print("SYSTEM: Stabilizing... DO NOT MOVE ROBOT")
        self.imu = IMU.get_default_imu()

        # Wait for the robot to settle before calibrating "Zero"
        time.sleep(1.5)
        self.imu.calibrate()
        self.imu.reset_yaw()
        print("SYSTEM: Gyro Calibrated and Ready.")

    def _setup_tetrix_hardware(self):
        # --- 3. MOTOR HARDWARE SETUP (MDD10A) ---
        # Left Motor connections
        self.left_pwm = PWM(Pin(16))     # GP16 controls Speed
        self.left_dir = Pin(17, Pin.OUT) # GP17 controls Direction (0 or 1)

        # Right Motor connections
        self.right_pwm = PWM(Pin(18))    # GP18 controls Speed
        self.right_dir = Pin(19, Pin.OUT)# GP19 controls Direction (0 or 1)

        # Set PWM frequency to 20kHz for smooth, quiet motor operation
        self.left_pwm.freq(20000)
        self.right_pwm.freq(20000)
        self.stop()  # Make sure motors start OFF

        # --- 4. ENCODER HARDWARE SETUP ---
        # Phase B pins allow us to determine direction (Forward/Backward)
        self.left_enc_b = Pin(self.left_encoder_pins[1], Pin.IN, Pin.PULL_UP)
        self.right_enc_b = Pin(self.right_encoder_pins[1], Pin.IN, Pin.PULL_UP)

        # Set up Interrupts: When Phase A goes HIGH, call the counting function
        Pin(self.left_encoder_pins[0], Pin.IN, Pin.PULL_UP).irq(trigger=Pin.IRQ_RISING, handler=self._count_left)
        Pin(self.right_encoder_pins[0], Pin.IN, Pin.PULL_UP).irq(trigger=Pin.IRQ_RISING, handler=self._count_right)

    # --- ENCODER COUNTS (both kinds of robot) ---
    def reset_ticks(self):
        # Set both distance counters back to zero.
        if self.is_xrp:
            self._xrp_left.reset_encoder_position()
            self._xrp_right.reset_encoder_position()
        self.left_ticks = 0
        self.right_ticks = 0

    def get_left_ticks(self):
        return self._xrp_left.get_position_counts() if self.is_xrp else self.left_ticks

    def get_right_ticks(self):
        return self._xrp_right.get_position_counts() if self.is_xrp else self.right_ticks

    # --- INTERRUPT HANDLERS (Background Counting) ---
    def _count_left(self, pin):
        # Called every time the left wheel moves. Increments or decrements ticks.
        if self.left_enc_b.value() > 0:
            self.left_ticks -= 1
        else:
            self.left_ticks += 1

    def _count_right(self, pin):
        # Called every time the right wheel moves. Mirrors left side logic.
        if self.right_enc_b.value() > 0:
            self.right_ticks += 1
        else:
            self.right_ticks -= 1

    # --- TIME LIMIT HELPERS ---
    def set_deadline(self, seconds):
        # Every move must finish within `seconds` from now (used for autonomous).
        self._deadline = time.ticks_add(time.ticks_ms(), int(seconds * 1000))

    def clear_deadline(self):
        # Remove the deadline set by set_deadline().
        self._deadline = None

    def _out_of_time(self, start_ms, timeout_s):
        # True if this move's own timeout OR the overall deadline has passed.
        now = time.ticks_ms()
        if self.abort_check is not None and self.abort_check():
            self._deadline = now  # every later move ends at once too
            return True
        if timeout_s is not None and time.ticks_diff(now, start_ms) > timeout_s * 1000:
            return True
        if self._deadline is not None and time.ticks_diff(self._deadline, now) <= 0:
            return True
        return False

    def wait(self, seconds):
        # Pause with the motors off. Use this instead of time.sleep() in
        # autonomous: it ends early at the deadline or when the match is reset.
        self.stop()
        start = time.ticks_ms()
        while not self._out_of_time(start, seconds):
            time.sleep(0.01)

    # --- CORE MOTOR CONTROL ---
    def _set_motors(self, left_speed, right_speed):
        # Standardizes motor directions.
        # Positive speed = Forward motion for both sides.
        if self.is_xrp:
            self._xrp_left.set_effort(max(-1.0, min(1.0, left_speed)))
            self._xrp_right.set_effort(max(-1.0, min(1.0, right_speed)))
            return
        # --- Left Side Direction ---
        if left_speed >= 0:
            self.left_dir.value(0) # Forward logic
        else:
            self.left_dir.value(1) # Reverse logic
        # Write speed (Duty Cycle) from 0 to 65535
        self.left_pwm.duty_u16(int(min(abs(left_speed), 1.0) * 65535))

        # --- Right Side Direction ---
        if right_speed >= 0:
            self.right_dir.value(0) # Forward logic
        else:
            self.right_dir.value(1) # Reverse logic
        self.right_pwm.duty_u16(int(min(abs(right_speed), 1.0) * 65535))

    def stop(self):
        # Hard stop for both motors.
        if self.is_xrp:
            self._xrp_left.set_effort(0)
            self._xrp_right.set_effort(0)
            return
        self.left_pwm.duty_u16(0)
        self.right_pwm.duty_u16(0)

    # --- TELEOP (JOYSTICK) DRIVING ---
    def arcade(self, forward, turn):
        # Arcade drive: one value for forward/backward, one for turning.
        #   forward: -1.0 (full backward) to 1.0 (full forward)
        #   turn:    -1.0 (spin left) to 1.0 (spin right)
        # Example in teleop: bot.arcade(pad.left_y, pad.right_x)
        self.drive_manual(turn, forward)

    def tank(self, left, right):
        # Tank drive: each side gets its own value, -1.0 to 1.0.
        # Example in teleop: bot.tank(pad.left_y, pad.right_y)
        self._set_motors(max(-1.0, min(1.0, left)), max(-1.0, min(1.0, right)))

    def drive_pad(self, pad):
        # Drive the way the driver station's Drive setting says (pad.drive_mode):
        #   1 = one stick:        left stick up/down drives, left stick left/right turns
        #   2 = two-stick arcade: left stick up/down drives, right stick left/right turns
        #   3 = tank:             left stick = left wheels, right stick = right wheels
        # Example in teleop: bot.drive_pad(pad)
        mode = getattr(pad, "drive_mode", 2)
        if mode == 1:
            self.arcade(pad.left_y, pad.left_x)
        elif mode == 3:
            self.tank(pad.left_y, pad.right_y)
        else:
            self.arcade(pad.left_y, pad.right_x)

    def drive_manual(self, turn_axis, speed_axis):
        # Arcade drive from joystick values (-1.0 to 1.0).
        # speed_axis: Forward/Backward    turn_axis: Left/Right
        # Does not block - call it over and over in a loop.
        left_speed = max(-1.0, min(1.0, speed_axis + turn_axis))
        right_speed = max(-1.0, min(1.0, speed_axis - turn_axis))
        self._set_motors(left_speed, right_speed)

    # --- SERVOS ---
    def servo(self, port):
        # The servo plugged into servo port 1-4 on the XRP board.
        #   bot.servo(1).angle(90)   -> move servo 1 to 90 degrees (0-180)
        #   bot.servo(1).off()       -> stop holding (the servo goes limp)
        if port not in (1, 2, 3, 4):
            raise ValueError("Servo port must be 1, 2, 3 or 4, not %r" % (port,))
        if port not in self._servos:
            self._servos[port] = Servo(port)
        return self._servos[port]

    def motor(self, port):
        # The small motor on the XRP's Motor 3 or Motor 4 port.
        #   bot.motor(3).run(60)    bot.motor(3).stop()
        if port not in (3, 4):
            raise ValueError("Motor port must be 3 or 4, not %r (1 and 2 drive the robot)" % (port,))
        if port == 3 and self.board == "V1":
            raise ValueError("Motor 3 can't be used on a V1 board: its pins carry the drive encoders. Use Motor 4.")
        if port not in self._aux:
            self._aux[port] = AuxMotor(port)
        return self._aux[port]

    def stop_all(self):
        # Stop everything that moves: the drive motors, Motor 3/4, and continuous servos.
        # (Position servos keep holding where they are.) The match engine uses this for
        # its safety stops; bot.stop() stops only the drive motors.
        self.stop()
        for m in self._aux.values():
            m.stop()
        for s in self._servos.values():
            if s._cont:
                s.stop()

    def release_servos(self):
        # Let every servo go limp (the match engine does this when a match ends).
        for s in self._servos.values():
            s.off()

    # --- HIGH LEVEL NAVIGATION ---
    def drive(self, feet, limit_speed=0.5, timeout=None):
        # Drives a specific distance while using the Gyro to stay on a straight line.
        #
        # timeout: seconds before giving up. If left out, it is 3 seconds plus
        # 3 seconds per foot. Returns True if the distance was reached,
        # False if time ran out.
        if timeout is None:
            timeout = 3 + 3 * abs(feet)
        start = time.ticks_ms()
        if self._out_of_time(start, timeout):
            return False  # Autonomous deadline already passed - do nothing

        self.reset_ticks()
        direction = 1 if feet > 0 else -1
        target = feet * self.TICKS_PER_FOOT
        if abs(target) > 2 * self.STOP_EARLY_TICKS:
            target -= direction * self.STOP_EARLY_TICKS

        # Zero the gyro so that 'straight' is currently 0.0 degrees
        self.imu.reset_yaw()
        time.sleep(0.1)

        reached = False
        while not self._out_of_time(start, timeout):
            # 1. Calculate base movement speed
            error = target - self.get_left_ticks()
            base_speed = error * self.KP

            # Constraints: Don't exceed limit, don't go below minimum power
            if abs(base_speed) > limit_speed: base_speed = limit_speed * direction
            if abs(error) < 15:  # Stop when close enough (ticks)
                reached = True
                break
            if abs(base_speed) < self.MIN_SPEED: base_speed = self.MIN_SPEED * direction

            # 2. Course Correction Logic
            # Goal is 0 degrees. angle_error = (Target - Current)
            angle_error = 0 - (-self.imu.get_yaw())
            correction = angle_error * self.STR_KP

            # 3. Combine base speed with steering correction
            l_out = base_speed + correction
            r_out = base_speed - correction

            self._set_motors(l_out, r_out)
            time.sleep(0.01)

        self.stop()
        if not reached:
            print("WARNING: drive() ran out of time")
        time.sleep(0.2) # Wait for physical wobble to stop
        return reached

    def turn_gyro(self, target_angle, limit_speed=0.4, timeout=None):
        # Rotates the robot in place to a specific relative angle using the Gyro.
        # Positive angle = turn right.
        #
        # timeout: seconds before giving up. If left out, it is 2 seconds plus
        # 1 second per 45 degrees. Returns True if the angle was reached,
        # False if time ran out.
        if timeout is None:
            timeout = 2 + abs(target_angle) / 45
        start = time.ticks_ms()
        if self._out_of_time(start, timeout):
            return False

        self.imu.reset_yaw() # Zero the gyro before starting the turn
        time.sleep(0.1)

        reached = False
        while not self._out_of_time(start, timeout):
            # Current angle (inverted so Right turns are positive)
            current_heading = -self.imu.get_yaw()
            error = target_angle - current_heading

            # Calculate rotation speed
            speed = error * self.GYRO_KP

            # Constraints
            if abs(speed) > limit_speed:
                speed = limit_speed * (1 if error > 0 else -1)
            if abs(error) < 2.0:
                reached = True
                break # Stop within a 2-degree window
            if abs(speed) < self.MIN_SPEED:
                speed = self.MIN_SPEED * (1 if error > 0 else -1)

            # One motor forward, one motor backward to spin in place
            self._set_motors(speed, -speed)
            time.sleep(0.01)

        self.stop()
        if not reached:
            print("WARNING: turn_gyro() ran out of time")
        time.sleep(0.2)
        return reached
