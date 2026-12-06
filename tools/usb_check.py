#!/usr/bin/env python3
"""Check that the tree receives frames over USB, and say what's wrong if not.

Close `pio device monitor` first, then:

    python tools/usb_check.py --port COM5
    python tools/usb_check.py --port /dev/ttyUSB0

It shows what the board prints when the port opens, asks for its status,
lights the first 10 pixels white for a few seconds, then asks again and
checks the board counted the frames.
"""
from __future__ import annotations

import argparse
import re
import sys
import time

import numpy as np

from xmastree.geometry import firmware_led_count
from xmastree.link import DEFAULT_BAUD, SerialClient
from xmastree.nightdriver import pack_frame


def read_for(client: SerialClient, seconds: float) -> str:
    end, out = time.monotonic() + seconds, bytearray()
    while time.monotonic() < end:
        n = client.ser.in_waiting
        if n:
            out += client.ser.read(n)
        else:
            time.sleep(0.02)
    return out.decode("utf-8", "replace")


def command(client: SerialClient, text: str, wait: float = 0.6) -> str:
    client.ser.write(text.encode() + b"\r")
    client.ser.flush()
    return read_for(client, wait)


def show(title: str, text: str) -> None:
    print(f"--- {title} ---")
    print(text.strip() or "(nothing)")
    print()


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--port", required=True, help="serial port, e.g. COM5 or /dev/ttyUSB0")
    ap.add_argument("--baud", type=int, default=DEFAULT_BAUD)
    ap.add_argument("--leds", type=int, default=firmware_led_count(), help="pixel count (default %(default)s)")
    ap.add_argument("--lit", type=int, default=10, help="pixels to light (default %(default)s)")
    ap.add_argument("--seconds", type=float, default=4.0, help="how long to light them")
    args = ap.parse_args()

    client = SerialClient(args.port, args.baud, reset_wait=0)
    client.connect()
    try:
        show(f"opened {args.port}; the board said", read_for(client, 2.5))

        before = command(client, "status")
        show("status", before)
        if not before.strip():
            print("The board didn't answer. Check the port is the board's (the one\n"
                  "`pio device monitor` uses) and the baud rate matches.")
            return 1
        if "streamed frames received" not in before:
            print("The board answered but is running older firmware without USB streaming.\n"
                  "Upload again:  cd firmware && pio run -e sparkle_motion_usb -t upload")
            return 1

        frame = np.zeros((args.leds, 3), np.uint8)
        frame[: args.lit] = 255
        data = pack_frame(frame)
        sent, end = 0, time.monotonic() + args.seconds
        print(f"lighting the first {args.lit} of {args.leds} pixels white for {args.seconds:g} s...")
        while time.monotonic() < end:
            client.ser.write(data)
            client.ser.flush()
            sent += 1
            time.sleep(0.1)
        after = command(client, "status")  # still within the 1.5 s hold, so it says it's streaming
        show("status", after)
    finally:
        client.close()

    m = re.search(r"received: (\d+) over USB \((\d+) rejected\)", after)
    got, bad = (int(m.group(1)), int(m.group(2))) if m else (0, 0)
    m0 = re.search(r"received: (\d+) over USB \((\d+) rejected\)", before)
    if m0:
        got, bad = got - int(m0.group(1)), bad - int(m0.group(2))
    print(f"sent {sent} frames; the board received {got} and rejected {bad}")
    if got >= sent * 0.9:
        print("USB streaming works. If no pixels lit, the problem is after the board:\n"
              "check brightness (type `status`), the data wire to the strip and its power.")
        return 0
    if got == 0 and bad == 0:
        print("The board saw no frames at all. Tell Claude what this tool printed.")
    else:
        print("Frames are arriving damaged or incomplete. Try a different USB cable or port,\n"
              "and tell Claude what this tool printed.")
    return 1


if __name__ == "__main__":
    sys.exit(main())
