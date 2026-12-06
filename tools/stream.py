#!/usr/bin/env python3
"""Run effects on a PC and stream them to the tree over WiFi or USB.

Works with this repo's firmware, and should work with stock NightDriverStrip
built with COLORDATA_SERVER_ENABLED (same frame format, not yet tried).
Handy for trying out new effects in Python before porting them to the firmware.

    python tools/stream.py --list
    python tools/stream.py --host xmastree.local --effect "Candy Cane"
    python tools/stream.py --host 192.168.1.50 --cycle 30          # all effects, 30 s each
    python tools/stream.py --port COM5 --effect fire              # over USB (close the serial monitor first)
    python tools/stream.py --coords coords/tree.csv --effect fire
    python tools/stream.py --white 10        # 10 pixels full white, to measure current

Ctrl+C to stop; the tree goes back to its own effects a moment later.
"""
from __future__ import annotations

import argparse
import time

import numpy as np

from xmastree.effects import EFFECTS, by_name
from xmastree.geometry import Tree, default_tree, firmware_led_count
from xmastree.link import add_link_args, describe, open_link


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    add_link_args(ap)
    ap.add_argument("--coords", help="x,y,z file (default: coords/tree.csv if mapped, else a synthetic spiral)")
    ap.add_argument("--effect", help="effect to run (default: cycle through all)")
    ap.add_argument("--cycle", type=float, default=30.0, help="seconds per effect when cycling")
    ap.add_argument("--fps", type=float, help="frames per second (default 40 over WiFi, 25 over USB)")
    ap.add_argument("--brightness", type=float, default=1.0, help="0..1 scale applied before sending")
    ap.add_argument("--list", action="store_true", help="list the effects and exit")
    ap.add_argument("--white", type=int, metavar="N",
                    help="instead of effects, light the first N pixels full white (for measuring current)")
    ap.add_argument("--leds", type=int, default=firmware_led_count(), help="pixel count for --white (default %(default)s)")
    args = ap.parse_args()

    if args.list:
        for i, cls in enumerate(EFFECTS):
            print(f"{i:2d}  {cls.name}")
        return

    if args.white is not None:
        frame = np.zeros((args.leds, 3))
        frame[: args.white] = 1.0
        with open_link(args) as client:
            print(f"{args.white} pixels at full white; read the PSU current, then Ctrl+C")
            try:
                while True:
                    client.send(frame)
                    time.sleep(0.1)
            except KeyboardInterrupt:
                pass
        return

    tree = Tree.load(args.coords) if args.coords else default_tree()
    playlist = [by_name(args.effect)] if args.effect else [c for c in EFFECTS if c.in_cycle]
    fps = args.fps or (25.0 if args.port else 40.0)
    period = 1.0 / fps
    fade = 1.5

    with open_link(args) as client:
        k = 0
        eff, prev = playlist[0](tree), None
        t_eff = t_prev = 0.0
        switched = last = time.monotonic()
        print(f"streaming {eff.name} to {describe(args)}")
        try:
            while True:
                now = time.monotonic()
                dt, last = now - last, now
                if len(playlist) > 1 and now - switched > args.cycle:
                    k = (k + 1) % len(playlist)
                    prev, t_prev = eff, t_eff
                    eff, t_eff, switched = playlist[k](tree), 0.0, now
                    print(f"streaming {eff.name}")
                t_eff += dt
                frame = eff.frame(t_eff, dt)
                if prev is not None:
                    m = (now - switched) / fade
                    if m >= 1:
                        prev = None
                    else:
                        t_prev += dt
                        frame = prev.frame(t_prev, dt) * (1 - m) + frame * m
                client.send(np.clip(frame * args.brightness, 0, 1))
                time.sleep(max(0.0, period - (time.monotonic() - now)))
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
