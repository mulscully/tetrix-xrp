"""
Bluetooth rate test for the field program: how many gamepad lines a second each robot
gets when one laptop drives several robots at once.

    python rate_test.py XRP-220ec XRP-4a615          (any number of robots)
    python rate_test.py XRP-220ec XRP-4a615 --seconds 20

NOTHING MOVES: autonomous is turned off (AUTO,0) and every gamepad line is centered with
no buttons pressed. Each robot gets its own sender, so the writes overlap, as they will in
the field program.

Steps: each robot alone for a few seconds (baseline), then all robots together.
Close the XRP website and the driver stations first; a robot talks to one thing at a time.
"""

import argparse
import asyncio
import statistics
import time

from bleak import BleakClient, BleakScanner

RX = "6e400002-b5a3-f393-e0a9-e50e24dcca9e"   # laptop -> robot (acknowledged writes only)
TX = "6e400003-b5a3-f393-e0a9-e50e24dcca9e"   # robot -> laptop (indications)
CENTERED = b"P0000000000000000\n"            # 18 bytes: sticks centered, nothing pressed


class Robot:
    def __init__(self, name, device):
        self.name, self.device = name, device
        self.client = None
        self.states = []          # (time, line) from the robot

    async def connect(self):
        self.client = BleakClient(self.device)
        await self.client.connect(timeout=15)
        await self.client.start_notify(TX, self._heard)

    def _heard(self, _sender, data):
        for line in data.decode(errors="replace").split("\n"):
            if line.strip():
                self.states.append((time.monotonic(), line.strip()))

    async def send(self, text):
        await self.client.write_gatt_char(RX, text.encode() if isinstance(text, str) else text, response=True)

    async def stream(self, seconds):
        """Send centered gamepad lines back to back for `seconds`; return the send times."""
        stamps = []
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            await self.send(CENTERED)
            stamps.append(time.monotonic())
        return stamps

    async def close(self):
        if self.client and self.client.is_connected:
            try:
                await self.send("STOP\nBYE\n")
            except Exception:
                pass   # the robot hangs up on BYE before answering: expected
            try:
                await self.client.disconnect()
            except Exception:
                pass


def report(label, name, stamps, seconds):
    gaps = [b - a for a, b in zip(stamps, stamps[1:])]
    rate = len(stamps) / seconds
    if gaps:
        print(f"  {label:9} {name:11} {rate:5.1f} lines/s   gap median {statistics.median(gaps) * 1000:4.0f} ms"
              f"   worst {max(gaps) * 1000:4.0f} ms   gaps over 300 ms: {sum(g > 0.3 for g in gaps)}")
    else:
        print(f"  {label:9} {name:11} no lines got through")


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("names", nargs="+")
    ap.add_argument("--seconds", type=float, default=10)
    args = ap.parse_args()

    print("Looking for", ", ".join(args.names), "...")
    found = {}
    def heard(device, adv):
        name = adv.local_name or device.name
        if name in args.names:
            found[name] = device
    scanner = BleakScanner(detection_callback=heard)
    await scanner.start()
    end = time.monotonic() + 10
    while time.monotonic() < end and len(found) < len(args.names):
        await asyncio.sleep(0.2)
    await scanner.stop()
    missing = [n for n in args.names if n not in found]
    if missing:
        print("Not found:", ", ".join(missing), "- are they on, and not connected to anything else?")
        return

    robots = [Robot(n, found[n]) for n in args.names]
    connected = []

    async def keep_connected_alive():
        # While the next robot connects, the ones already connected get a centered line
        # every 2 s. Silent robots hang up after 10 s, and with 3 robots connecting one
        # after another the first ones waited too long (that dropped one robot, 2026-11-30).
        while True:
            await asyncio.sleep(2)
            for o in list(connected):
                try:
                    await o.send(CENTERED)
                except Exception:
                    pass

    try:
        ka = asyncio.ensure_future(keep_connected_alive())
        try:
            for r in robots:
                print("Connecting", r.name)
                await r.connect()
                connected.append(r)
            await asyncio.sleep(1.5)
        finally:
            ka.cancel()
        for r in robots:
            last = r.states[-1][1] if r.states else "nothing yet"
            print(f"  {r.name} says: {last}")
            await r.send("AUTO,0\nSTART\n")           # straight to teleop; centered lines = no motion
        await asyncio.sleep(0.5)

        base = min(5, args.seconds)
        print(f"\nEach robot alone ({base:.0f} s each; the others get one line every 2 s so they")
        print("don't hang up - a robot drops a laptop that has said nothing for 10 s):")
        for r in robots:
            others = [o for o in robots if o is not r]
            async def keep_alive():
                while True:
                    await asyncio.sleep(2)
                    for o in others:
                        await o.send(CENTERED)
            ka = asyncio.ensure_future(keep_alive())
            try:
                report("alone", r.name, await r.stream(base), base)
            finally:
                ka.cancel()
            await asyncio.sleep(0.3)

        print(f"\nAll {len(robots)} robots at once ({args.seconds:.0f} s, one sender per robot):")
        results = await asyncio.gather(*(r.stream(args.seconds) for r in robots))
        for r, stamps in zip(robots, results):
            report("together", r.name, stamps, args.seconds)
        for r in robots:
            teleop = sum(1 for _, s in r.states if s == "STATE,TELEOP")
            errs = [s for _, s in r.states if s.startswith("ERR")]
            print(f"  {r.name}: {teleop} STATE,TELEOP lines heard" + (f", errors: {errs}" if errs else ""))
    finally:
        for r in robots:
            try:
                await r.send("RESET\n")
            except Exception:
                pass
        await asyncio.sleep(0.5)
        for r in robots:
            await r.close()
        print("\nDone. Robots are back to WAITING (or disconnected).")


if __name__ == "__main__":
    asyncio.run(main())
