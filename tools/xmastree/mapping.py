"""Turn four camera views of the lit tree into 3D LED coordinates.

Method (after Matt Parker's xmastree projects): light one LED at a time and
photograph the tree from the front, then turn the tree a quarter turn and
repeat, four times. Each photo gives an LED's horizontal position (u) and
height (v) in pixels.

Convention: the camera stays put and the tree turns ANTICLOCKWISE (seen from
above) by 90 degrees between views. In world coordinates fixed to the tree:

    view   0:  u - c =  s * x        view 180:  u - c = -s * x
    view  90:  u - c = -s * y        view 270:  u - c =  s * y
    every view: v (pixels, downwards) = v0 - s * z

c is the trunk's pixel column and s the pixels-per-unit scale. Turning the
tree clockwise instead just mirrors the result (the effects still work, but
rotating ones turn the other way); fix it with --mirror.

Because LEDs on a strip are a fixed distance apart, each LED must sit close
to its neighbours. Points that don't (usually LEDs hidden behind branches in
the view that was used) are replaced by interpolating between neighbours.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from .geometry import Tree

VIEWS = (0, 90, 180, 270)


# ----------------------------------------------------------------- view I/O
def save_view(path, rows) -> None:
    """rows: iterable of (index, u, v, peak)."""
    with open(path, "w") as f:
        f.write("index,u,v,peak\n")
        for i, u, v, p in rows:
            f.write(f"{int(i)},{u:.1f},{v:.1f},{p:.1f}\n")


def load_view(path, n: int | None = None) -> np.ndarray:
    """Returns an (n, 3) array of u, v, peak, NaN where an LED is missing."""
    data = np.genfromtxt(path, delimiter=",", names=True)
    data = np.atleast_1d(data)
    idx = data["index"].astype(int)
    n = n if n is not None else int(idx.max()) + 1
    out = np.full((n, 3), np.nan)
    ok = (idx >= 0) & (idx < n)
    out[idx[ok]] = np.stack([data["u"], data["v"], data["peak"]], axis=1)[ok]
    return out


# ----------------------------------------------------------------- solving
@dataclass
class SolveReport:
    n: int
    seen_per_view: dict = field(default_factory=dict)
    never_seen: int = 0
    outliers: int = 0
    pitch_px: float = float("nan")

    def __str__(self) -> str:
        seen = ", ".join(f"{a}deg {c}" for a, c in self.seen_per_view.items())
        return (f"{self.n} LEDs. Clearly seen per view: {seen}. "
                f"Not usable in any view: {self.never_seen}. "
                f"Out of line with their neighbours and fixed: {self.outliers}. "
                f"Typical spacing: {self.pitch_px:.1f} px.")


def _pick(cands):
    """cands: list of (value, weight) arrays; per LED take the brightest valid one."""
    vals = np.stack([c[0] for c in cands])
    wts = np.stack([np.where(np.isnan(c[0]), -1.0, c[1]) for c in cands])
    best = np.argmax(wts, axis=0)
    out = vals[best, np.arange(vals.shape[1])]
    out[np.max(wts, axis=0) < 0] = np.nan
    return out


def _centre(a, b) -> float:
    """Trunk column from a pair of opposite views: u_a + u_b = 2c."""
    both = ~np.isnan(a) & ~np.isnan(b)
    if both.sum() >= 10:
        return float(np.median((a[both] + b[both]) / 2))
    vals = np.concatenate([a[~np.isnan(a)], b[~np.isnan(b)]])
    return float(np.median(vals)) if len(vals) else 0.0


def _fill_gaps(P: np.ndarray, bad: np.ndarray) -> np.ndarray:
    good = np.flatnonzero(~bad)
    if len(good) == 0:
        raise ValueError("no usable LED positions; check the capture images")
    idx = np.arange(len(P))
    return np.stack([np.interp(idx, good, P[good, k]) for k in range(3)], axis=1)


def _segments(n: int, strips) -> list[tuple[int, int]]:
    """(start, end) index ranges of each strip; one range if strips don't add up to n."""
    if strips and sum(strips) == n:
        starts = np.cumsum([0] + list(strips))
        return [(int(a), int(b)) for a, b in zip(starts[:-1], starts[1:])]
    return [(0, n)]


def _fill_gaps_by_strip(P: np.ndarray, bad: np.ndarray, segs) -> np.ndarray:
    """_fill_gaps within each strip, so a missing LED isn't placed between the
    end of one strip and the start of the next."""
    out = P.copy()
    for a, b in segs:
        if (~bad[a:b]).any():
            out[a:b] = _fill_gaps(P[a:b], bad[a:b])
        else:  # a whole strip unseen: fall back to filling across strips
            out[a:b] = _fill_gaps(P, bad)[a:b]
    return out


def solve(views: dict[int, np.ndarray], min_peak_frac: float = 0.35, outlier_pitches: float = 4.0,
          mirror: bool = False, strips=None) -> tuple[Tree, SolveReport]:
    """views: {angle: (n,3) array of u, v, peak} for angles 0, 90, 180, 270
    (missing views are allowed but give worse results). strips: pixels on each
    strip (e.g. [100, 100]), so the spacing check doesn't run across the jump
    from the end of one strip to the start of the next."""
    n = max(len(v) for v in views.values())
    segs = _segments(n, strips)
    seg_of = np.zeros(n, int)
    for k, (a, b) in enumerate(segs):
        seg_of[a:b] = k
    rep = SolveReport(n=n)
    u, v, w = {}, {}, {}
    for a in VIEWS:
        arr = views.get(a)
        if arr is None:
            arr = np.full((n, 3), np.nan)
        peak = arr[:, 2]
        thresh = min_peak_frac * np.nanmedian(peak) if np.any(~np.isnan(peak)) else np.inf
        ok = ~np.isnan(peak) & (peak >= thresh)
        u[a] = np.where(ok, arr[:, 0], np.nan)
        v[a] = np.where(ok, arr[:, 1], np.nan)
        w[a] = np.where(ok, peak, 0.0)
        rep.seen_per_view[a] = int(ok.sum())

    cx, cy = _centre(u[0], u[180]), _centre(u[90], u[270])
    x = _pick([(u[0] - cx, w[0]), (-(u[180] - cx), w[180])])
    y = _pick([(-(u[90] - cy), w[90]), (u[270] - cy, w[270])])
    vs = np.stack([v[a] for a in VIEWS])
    ws = np.stack([np.where(np.isnan(v[a]), 0.0, w[a]) for a in VIEWS])
    with np.errstate(invalid="ignore", divide="ignore"):
        z = -np.nansum(vs * ws, axis=0) / ws.sum(axis=0)
    P = np.stack([x, y, z], axis=1)
    if mirror:
        P[:, 1] *= -1

    bad = np.isnan(P).any(axis=1)
    rep.never_seen = int(bad.sum())
    P = _fill_gaps_by_strip(P, bad, segs)

    # strip constraint: compare each LED with the median of its neighbours
    steps = np.concatenate([np.linalg.norm(np.diff(P[a:b][~bad[a:b]], axis=0), axis=1) for a, b in segs])
    pitch = float(np.median(steps)) if len(steps) else 1.0
    rep.pitch_px = pitch
    outlier = np.zeros(n, bool)
    for _ in range(3):
        newly = np.zeros(n, bool)
        for i in range(n):
            nb = [j for j in range(i - 3, i + 4)
                  if j != i and 0 <= j < n and seg_of[j] == seg_of[i] and not outlier[j]]
            if len(nb) < 2:
                continue
            if np.linalg.norm(P[i] - np.median(P[nb], axis=0)) > outlier_pitches * pitch:
                newly[i] = True
        newly &= ~outlier
        if not newly.any():
            break
        outlier |= newly
        P = _fill_gaps_by_strip(P, bad | outlier, segs)
    rep.outliers = int((outlier & ~bad).sum())

    return Tree(P).normalised(), rep


# ----------------------------------------------------------------- simulation
class SimRig:
    """A pretend camera looking at a known tree: used for dry runs of the
    capture script and to test the solver. Far-side LEDs come out dim, and some
    hidden ones are seen in the wrong place (light bouncing off branches)."""

    def __init__(self, tree: Tree, size=(1280, 720), scale=220.0, seed=0):
        self.tree, self.size, self.scale = tree, size, scale
        self.c, self.v0 = size[0] / 2, size[1] - 40
        self.rng = np.random.default_rng(seed)

    def observe(self, angle: int) -> np.ndarray:
        """(n,3) u, v, peak for each LED as the capture script would measure it."""
        t, a, s = self.tree, np.radians(angle), self.scale
        xr = t.x * np.cos(a) - t.y * np.sin(a)
        depth = t.x * np.sin(a) + t.y * np.cos(a)  # > 0: behind the trunk
        u = self.c + s * xr + self.rng.normal(0, 1.5, t.n)
        v = self.v0 - s * t.z + self.rng.normal(0, 1.5, t.n)
        hidden = depth > 0.15 * self.rng.uniform(0.5, 1.5, t.n)
        peak = np.where(hidden, self.rng.uniform(15, 110, t.n), self.rng.uniform(160, 250, t.n))
        stray = hidden & (self.rng.random(t.n) < 0.35)
        u[stray] += self.rng.normal(0, 0.4 * s, stray.sum())
        v[stray] += self.rng.normal(0, 0.4 * s, stray.sum())
        junk = self.rng.random(t.n) < 0.02         # reflections, a passing cat...
        u[junk] = self.rng.uniform(0, self.size[0], junk.sum())
        v[junk] = self.rng.uniform(0, self.size[1], junk.sum())
        return np.stack([u, v, peak], axis=1)

    def image(self, angle: int, lit: np.ndarray) -> np.ndarray:
        """Greyscale image (uint8) of the tree with the given LEDs lit (bool array)."""
        obs = self.observe(angle) if not hasattr(self, "_cache") or self._cache[0] != angle else self._cache[1]
        self._cache = (angle, obs)
        w, h = self.size
        img = self.rng.normal(6, 2, (h, w))
        yy, xx = np.mgrid[-12:13, -12:13]
        blob = np.exp(-(xx ** 2 + yy ** 2) / (2 * 4.0 ** 2))
        for i in np.flatnonzero(lit):
            u, v, p = obs[i]
            ui, vi = int(round(u)), int(round(v))
            if 12 <= ui < w - 12 and 12 <= vi < h - 12:
                img[vi - 12:vi + 13, ui - 12:ui + 13] += p * blob
        return np.clip(img, 0, 255).astype(np.uint8)


def load_views(folder) -> dict[int, np.ndarray]:
    folder = Path(folder)
    views = {}
    for a in VIEWS:
        p = folder / f"view_{a}.csv"
        if p.exists():
            views[a] = load_view(p)
    if not views:
        raise FileNotFoundError(f"no view_<angle>.csv files in {folder}")
    n = max(len(v) for v in views.values())
    return {a: (np.vstack([v, np.full((n - len(v), 3), np.nan)]) if len(v) < n else v) for a, v in views.items()}
