#!/usr/bin/env python3
"""Preview effects without the tree: renders an animated GIF, or a contact
sheet with one frame of every effect.

    python tools/preview.py --effect "Candy Cane" --out candy.gif
    python tools/preview.py --effect all --out all.gif --seconds 4
    python tools/preview.py --sheet docs/img/effects.png
    python tools/preview.py --coords coords/tree.csv --effect fire --out fire.gif

Without --coords, coords/tree.csv is used once you've mapped the tree, else a
synthetic spiral with the firmware's pixel count.
"""
from __future__ import annotations

import argparse

from xmastree.effects import EFFECTS, by_name
from xmastree.geometry import Tree, default_tree
from xmastree.render import Renderer, contact_sheet


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--coords", help="x,y,z file (default: coords/tree.csv if mapped, else a synthetic spiral)")
    ap.add_argument("--effect", default="all", help='effect name, or "all" (default)')
    ap.add_argument("--seconds", type=float, default=6.0, help="length per effect")
    ap.add_argument("--fps", type=float, default=20.0)
    ap.add_argument("--spin", type=float, default=12.0, help="degrees per second the view turns")
    ap.add_argument("--size", default="300x400", help="WIDTHxHEIGHT in pixels")
    ap.add_argument("--out", default="preview.gif", help="GIF to write")
    ap.add_argument("--sheet", help="write a PNG contact sheet of all effects instead of a GIF")
    args = ap.parse_args()

    tree = Tree.load(args.coords) if args.coords else default_tree()
    w, h = (int(v) for v in args.size.lower().split("x"))
    ren = Renderer(tree, w, h)

    if args.sheet:
        tiles = []
        for cls in EFFECTS:
            eff, t, dt = cls(tree, seed=3), 0.0, 1 / 30
            best, best_sum = None, -1.0
            while t < 4.0:  # brightest frame between 2 and 4 s shows the effect in action
                cols = eff.frame(t, dt)
                if t >= 2.0 and cols.sum() > best_sum:
                    best, best_sum = cols, cols.sum()
                t += dt
            tiles.append((cls.name, ren.frame(best, view_angle=20)))
        contact_sheet(tiles, cols=5).save(args.sheet)
        print(f"wrote {args.sheet}")
        return

    classes = EFFECTS if args.effect.lower() == "all" else [by_name(args.effect)]
    frames, dt, angle = [], 1 / args.fps, 0.0
    for cls in classes:
        eff = cls(tree, seed=3)
        for k in range(int(args.seconds * args.fps)):
            frames.append(ren.frame(eff.frame(k * dt, dt), view_angle=angle))
            angle += args.spin * dt
    frames[0].save(args.out, save_all=True, append_images=frames[1:], duration=int(1000 / args.fps), loop=0)
    print(f"wrote {args.out}: {len(frames)} frames")


if __name__ == "__main__":
    main()
