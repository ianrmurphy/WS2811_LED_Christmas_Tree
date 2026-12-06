#!/usr/bin/env python3
"""Animations as CSV files, in the format used by Matt Parker's xmastree2021
(one row per frame: FRAME_ID, then R_0,G_0,B_0, R_1,G_1,B_1, ... as 0-255).

  export  render one of our effects to a CSV (e.g. to view in MPTree, the
          browser viewer for GIFT coordinates and CSV animations)
  remap   convert a CSV made for another tree (e.g. Matt's 500 LEDs) to ours,
          by giving each of our LEDs the colour of the nearest LED on theirs
  play    stream a CSV to the tree

    python tools/csv_tools.py export --effect "Candy Cane" --seconds 10 --out candy.csv
    python tools/csv_tools.py remap fire.csv --from-coords coords_2021.csv --to-coords coords/tree.csv --out fire_ours.csv
    python tools/csv_tools.py play fire_ours.csv --host xmastree.local --fps 30
    python tools/csv_tools.py play fire_ours.csv --port COM5 --fps 25     # over USB
"""
from __future__ import annotations

import argparse
import time

import numpy as np

from xmastree.effects import by_name
from xmastree.geometry import Tree, default_tree
from xmastree.link import add_link_args


def write_csv(path, frames: np.ndarray) -> None:
    """frames: (F, N, 3) uint8."""
    f_count, n, _ = frames.shape
    header = ["FRAME_ID"] + [f"{c}_{i}" for i in range(n) for c in "RGB"]
    with open(path, "w") as f:
        f.write(",".join(header) + "\n")
        for k in range(f_count):
            f.write(str(k) + "," + ",".join(map(str, frames[k].reshape(-1))) + "\n")


def read_csv(path) -> np.ndarray:
    """Returns (F, N, 3) uint8. Accepts files with or without the header row."""
    rows = []
    with open(path) as f:
        for line in f:
            parts = line.strip().split(",")
            if not parts or not parts[0].strip().lstrip("-").replace(".", "").isdigit():
                continue  # header or blank
            vals = [int(float(v)) for v in parts[1:] if v.strip() != ""]
            rows.append(vals[: len(vals) // 3 * 3])
    if not rows:
        raise ValueError(f"no frames in {path}")
    n = min(len(r) for r in rows) // 3
    return np.clip(np.array([r[: n * 3] for r in rows]), 0, 255).astype(np.uint8).reshape(len(rows), n, 3)


def _unit(tree: Tree) -> np.ndarray:
    """Scale a tree to unit base radius and unit height so differently
    proportioned trees line up."""
    xyz = tree.xyz.copy()
    xyz[:, 2] -= xyz[:, 2].min()
    r = np.percentile(np.hypot(xyz[:, 0], xyz[:, 1]), 98) or 1.0
    xyz[:, :2] /= r
    xyz[:, 2] /= xyz[:, 2].max() or 1.0
    return xyz


def nearest_map(src: Tree, dst: Tree) -> np.ndarray:
    """For each LED of dst, the index of the nearest LED of src."""
    a, b = _unit(src), _unit(dst)
    d2 = ((b[:, None, :] - a[None, :, :]) ** 2).sum(axis=2)
    return np.argmin(d2, axis=1)


def cmd_export(args) -> None:
    tree = Tree.load(args.coords) if args.coords else default_tree()
    eff, dt = by_name(args.effect)(tree, seed=1), 1.0 / args.fps
    frames = np.array([np.clip(np.rint(eff.frame(k * dt, dt) * 255), 0, 255)
                       for k in range(int(args.seconds * args.fps))], dtype=np.uint8)
    write_csv(args.out, frames)
    print(f"wrote {args.out}: {len(frames)} frames of {tree.n} LEDs")


def cmd_remap(args) -> None:
    frames = read_csv(args.csv)
    src, dst = Tree.load(args.from_coords), Tree.load(args.to_coords)
    if frames.shape[1] != src.n:
        raise SystemExit(f"{args.csv} has {frames.shape[1]} LEDs but {args.from_coords} has {src.n}")
    write_csv(args.out, frames[:, nearest_map(src, dst)])
    print(f"wrote {args.out}: {len(frames)} frames remapped from {src.n} to {dst.n} LEDs")


def cmd_play(args) -> None:
    from xmastree.link import open_link
    frames = read_csv(args.csv)
    period = 1.0 / args.fps
    with open_link(args) as client:
        print(f"playing {len(frames)} frames of {frames.shape[1]} LEDs at {args.fps} fps (Ctrl+C to stop)")
        try:
            while True:
                for fr in frames:
                    start = time.monotonic()
                    client.send(fr)
                    time.sleep(max(0.0, period - (time.monotonic() - start)))
                if not args.loop:
                    break
        except KeyboardInterrupt:
            pass


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)

    e = sub.add_parser("export", help="render an effect to CSV")
    e.add_argument("--effect", required=True)
    e.add_argument("--coords", help="x,y,z file (default: coords/tree.csv if mapped, else a synthetic spiral)")
    e.add_argument("--seconds", type=float, default=10)
    e.add_argument("--fps", type=float, default=30)
    e.add_argument("--out", required=True)
    e.set_defaults(fn=cmd_export)

    r = sub.add_parser("remap", help="convert a CSV made for another tree")
    r.add_argument("csv")
    r.add_argument("--from-coords", required=True, help="coordinates of the tree the CSV was made for")
    r.add_argument("--to-coords", required=True, help="your tree's coordinates")
    r.add_argument("--out", required=True)
    r.set_defaults(fn=cmd_remap)

    p = sub.add_parser("play", help="stream a CSV to the tree")
    p.add_argument("csv")
    add_link_args(p)
    p.add_argument("--fps", type=float, default=30)
    p.add_argument("--once", dest="loop", action="store_false", help="play once instead of looping")
    p.set_defaults(fn=cmd_play)

    args = ap.parse_args()
    args.fn(args)


if __name__ == "__main__":
    main()
