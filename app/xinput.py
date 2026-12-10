"""
Xbox-style gamepads through Windows' own XInput (no pygame, no calibration).

XInput gives up to 4 controllers, numbered 1-4 by Windows (the ring light on an Xbox pad
shows which). It works even when the app's window isn't selected, and it can rumble a pad.
Pads that aren't XInput (most non-Xbox pads) don't appear: plug in Xbox-style pads.
"""

import ctypes
import time

from protocol import DEADZONE, TRIGGER_DEADZONE, empty_pad

MAX_PADS = 4


class _GAMEPAD(ctypes.Structure):
    _fields_ = [("wButtons", ctypes.c_ushort), ("bLeftTrigger", ctypes.c_ubyte),
                ("bRightTrigger", ctypes.c_ubyte), ("sThumbLX", ctypes.c_short),
                ("sThumbLY", ctypes.c_short), ("sThumbRX", ctypes.c_short), ("sThumbRY", ctypes.c_short)]


class _STATE(ctypes.Structure):
    _fields_ = [("dwPacketNumber", ctypes.c_ulong), ("Gamepad", _GAMEPAD)]


class _VIBRATION(ctypes.Structure):
    _fields_ = [("wLeftMotorSpeed", ctypes.c_ushort), ("wRightMotorSpeed", ctypes.c_ushort)]


_BUTTON_BITS = {
    "dpad_up": 0x0001, "dpad_down": 0x0002, "dpad_left": 0x0004, "dpad_right": 0x0008,
    "start": 0x0010, "back": 0x0020, "left_stick": 0x0040, "right_stick": 0x0080,
    "left_bumper": 0x0100, "right_bumper": 0x0200, "a": 0x1000, "b": 0x2000, "x": 0x4000, "y": 0x8000,
}


def _load():
    for dll in ("xinput1_4", "xinput1_3", "xinput9_1_0"):
        try:
            return ctypes.WinDLL(dll)
        except OSError:
            continue
    return None


class XInputPads:
    """The real Xbox controllers plugged into this laptop."""

    def __init__(self):
        self._dll = _load()
        self._rumble_until = {}

    def available(self):
        return self._dll is not None

    def connected(self):
        """Pad numbers 0-3 that are plugged in right now."""
        if not self._dll:
            return []
        state = _STATE()
        return [i for i in range(MAX_PADS) if self._dll.XInputGetState(i, ctypes.byref(state)) == 0]

    def read(self, index):
        """The pad by the names the robot code uses, or None if it isn't plugged in."""
        if not self._dll:
            return None
        state = _STATE()
        if self._dll.XInputGetState(index, ctypes.byref(state)) != 0:
            return None
        g = state.Gamepad
        stick = lambda v: max(-1.0, v / 32767)
        pad = empty_pad()
        pad.update(left_x=stick(g.sThumbLX), left_y=stick(g.sThumbLY),     # XInput: up is already +
                   right_x=stick(g.sThumbRX), right_y=stick(g.sThumbRY),
                   left_trigger=g.bLeftTrigger / 255, right_trigger=g.bRightTrigger / 255)
        for name in ("left_x", "left_y", "right_x", "right_y"):
            if abs(pad[name]) < DEADZONE:
                pad[name] = 0.0
        for name in ("left_trigger", "right_trigger"):
            if pad[name] < TRIGGER_DEADZONE:
                pad[name] = 0.0
        for name, bit in _BUTTON_BITS.items():
            pad[name] = bool(g.wButtons & bit)
        self._update_rumble(index)
        return pad

    def rumble(self, index, seconds=0.4, strength=0.6):
        """Shake a pad so the driver knows which one it is."""
        if not self._dll:
            return
        v = int(65535 * strength)
        self._dll.XInputSetState(index, ctypes.byref(_VIBRATION(v, v)))
        self._rumble_until[index] = time.monotonic() + seconds

    def _update_rumble(self, index):
        until = self._rumble_until.get(index)
        if until and time.monotonic() > until:
            self._dll.XInputSetState(index, ctypes.byref(_VIBRATION(0, 0)))
            del self._rumble_until[index]

    def stop_all_rumble(self):
        if self._dll:
            for i in range(MAX_PADS):
                self._dll.XInputSetState(i, ctypes.byref(_VIBRATION(0, 0)))


class DemoPads:
    """Pretend controllers for trying the app without hardware (--demo)."""

    def __init__(self, count=2):
        self.count = count
        self.rumbled = []

    def available(self):
        return True

    def connected(self):
        return list(range(self.count))

    def read(self, index):
        if index >= self.count:
            return None
        pad = empty_pad()
        t = time.monotonic()
        pad["left_y"] = round(0.5 * ((t * 0.5 + index) % 2 - 1), 2)   # slowly moving stick, to show it's live
        pad["a"] = int(t * 2 + index) % 4 == 0
        return pad

    def rumble(self, index, seconds=0.4, strength=0.6):
        self.rumbled.append(index)

    def stop_all_rumble(self):
        pass
