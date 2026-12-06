"""LED positions on the tree, in GIFT-style coordinates.

GIFT is the coordinate convention from Matt Parker's xmastree2020/2021 projects:
the trunk is the z axis, x and y run roughly from -1 to 1 (base radius = 1), and
z starts at 0 at the lowest LED and increases upwards in the same units as x/y.

Everything else in this package works from a `Tree`: effects are functions of
an LED's position, not of its index along the strip.
"""
from __future__ import annotations

import re
from pathlib import Path

import numpy as np

_NUMBER = re.compile(r"[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?")


class Tree:
    """LED coordinates plus the derived values that most effects need."""

    def __init__(self, xyz):
        xyz = np.asarray(xyz, dtype=float).reshape(-1, 3)
        self.xyz = xyz
        self.x, self.y, self.z = xyz[:, 0], xyz[:, 1], xyz[:, 2]
        self.r = np.hypot(self.x, self.y)          # distance from the trunk
        self.theta = np.arctan2(self.y, self.x)    # angle around the trunk, -pi..pi
        zmax = float(self.z.max()) if len(self.z) else 1.0
        self.zmax = zmax if zmax > 0 else 1.0
        self.h = np.clip(self.z / self.zmax, 0.0, 1.0)  # normalised height 0..1

    @property
    def n(self) -> int:
        return len(self.xyz)

    def __len__(self) -> int:
        return self.n

    # ------------------------------------------------------------------ I/O
    @classmethod
    def load(cls, path) -> "Tree":
        """Read x,y,z rows. Tolerates a header line, brackets and blank lines,
        so Matt's coords files and our own both load."""
        rows = []
        for line in Path(path).read_text(encoding="utf-8-sig").splitlines():
            nums = _NUMBER.findall(line)
            if len(nums) >= 3:
                rows.append([float(v) for v in nums[-3:]])
        if not rows:
            raise ValueError(f"no x,y,z rows found in {path}")
        return cls(np.array(rows))

    def save(self, path) -> None:
        Path(path).write_text(
            "".join(f"{x:.5f},{y:.5f},{z:.5f}\n" for x, y, z in self.xyz)
        )

    # ------------------------------------------------------------ helpers
    def normalised(self) -> "Tree":
        """Return a copy rescaled to GIFT: trunk at x=y=0, lowest LED at z=0,
        and the widest LED (98th percentile, to ignore stray points) at r=1."""
        xyz = self.xyz.copy()
        xyz[:, 2] -= xyz[:, 2].min()
        r = np.hypot(xyz[:, 0], xyz[:, 1])
        scale = np.percentile(r, 98) if len(r) else 1.0
        if scale > 0:
            xyz /= scale
        return Tree(xyz)


def synthetic_tree(
    n: int = 300,
    height: float = 2.6,
    turns: float = 7.0,
    weave: float = 0.25,
    jitter: float = 0.02,
    seed: int = 1,
) -> Tree:
    """A strip wound round a cone from the bottom up, weaving in and out of the
    branches, with LEDs equally spaced along the strip (as on a real strip).

    Useful for previewing effects and testing the mapping maths before the
    real tree has been mapped. `height` is in base-radius units: a 4.5 ft tree
    with a 0.55 m base radius is about 2.5.
    """
    rng = np.random.default_rng(seed)
    u = np.linspace(0.0, 0.97, 20000)          # parameter along the strip, base -> near tip
    phi = 2 * np.pi * turns * u
    radius = (1.0 - u) * (1.0 - weave * (0.5 + 0.5 * np.sin(5.3 * phi)))
    curve = np.stack([radius * np.cos(phi), radius * np.sin(phi), height * u], axis=1)

    # resample to equal arc-length spacing
    seg = np.linalg.norm(np.diff(curve, axis=0), axis=1)
    s = np.concatenate([[0.0], np.cumsum(seg)])
    target = np.linspace(0.0, s[-1], n)
    xyz = np.stack([np.interp(target, s, curve[:, k]) for k in range(3)], axis=1)
    xyz += rng.normal(0.0, jitter, xyz.shape)
    xyz[:, 2] -= xyz[:, 2].min()
    return Tree(xyz)


REPO = Path(__file__).resolve().parents[2]
TREE_CSV = REPO / "coords" / "tree.csv"
FIRMWARE_COORDS_H = REPO / "firmware" / "include" / "tree_coords.h"


def firmware_led_count(default: int = 300) -> int:
    """The pixel count the firmware was last generated for (TREE_NUM_LEDS)."""
    try:
        m = re.search(r"#define\s+TREE_NUM_LEDS\s+(\d+)", FIRMWARE_COORDS_H.read_text())
    except OSError:
        return default
    return int(m.group(1)) if m else default


def default_tree() -> Tree:
    """coords/tree.csv once the tree has been mapped, else a synthetic spiral
    with as many pixels as the firmware is built for."""
    if TREE_CSV.exists():
        return Tree.load(TREE_CSV)
    return synthetic_tree(firmware_led_count())
