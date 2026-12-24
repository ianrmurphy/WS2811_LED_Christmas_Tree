#!/usr/bin/env python3
"""Step 2 of mapping: combine the four views into 3D coordinates.

    python tools/map_solve.py mapping/ --out coords/tree.csv
    python tools/gen_header.py coords/tree.csv     # then rebuild the firmware

Also writes coords/tree.png, a front and top view of the result, so you can
check it looks like a cone. If the tree was turned clockwise between views
instead of anticlockwise, add --mirror.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

from xmastree.geometry import strip_lengths
from xmastree.mapping import load_views, solve


def check_image(tree, path: Path) -> None:
    """Front (x,z) and top (x,y) scatter plots, points coloured by strip index."""
    size, pad = 360, 20
    img = Image.new("RGB", (2 * size, size), (12, 14, 16))
    d = ImageDraw.Draw(img)
    hue = np.linspace(0, 0.8, tree.n)
    cols = [tuple(int(255 * c) for c in _hsv(h)) for h in hue]
    s_front = (size - 2 * pad) / max(tree.zmax, 2.0)
    s_top = (size - 2 * pad) / 2.2
    for i in range(tree.n):
        fx = size / 2 + tree.x[i] * s_front
        fy = size - pad - tree.z[i] * s_front
        tx = size + size / 2 + tree.x[i] * s_top
        ty = size / 2 - tree.y[i] * s_top
        d.ellipse([fx - 2, fy - 2, fx + 2, fy + 2], fill=cols[i])
        d.ellipse([tx - 2, ty - 2, tx + 2, ty + 2], fill=cols[i])
    d.text((8, 6), "front (x, z)", fill=(200, 200, 200))
    d.text((size + 8, 6), "top (x, y)   colour = position along strip", fill=(200, 200, 200))
    img.save(path)


def _hsv(h):
    import colorsys
    return colorsys.hsv_to_rgb(h, 0.9, 1.0)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("folder", help="folder with view_0.csv ... view_270.csv")
    ap.add_argument("--out", default="coords/tree.csv")
    ap.add_argument("--mirror", action="store_true", help="tree was turned clockwise between views")
    ap.add_argument("--min-brightness", type=float, default=0.35,
                    help="ignore detections dimmer than this fraction of the median (default 0.35)")
    args = ap.parse_args()

    views = load_views(args.folder)
    strips = strip_lengths()  # from firmware/include/config.h
    n = max(len(v) for v in views.values())
    if len(strips) > 1 and sum(strips) != n:
        print(f"note: the views have {n} LEDs but config.h says strips of {strips}; treating them as one strip")
    tree, report = solve(views, min_peak_frac=args.min_brightness, mirror=args.mirror, strips=strips)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    tree.save(out)
    check_image(tree, out.with_suffix(".png"))
    print(report)
    print(f"wrote {out} ({tree.n} LEDs, height {tree.zmax:.2f} x base radius) and {out.with_suffix('.png')}")


if __name__ == "__main__":
    main()
