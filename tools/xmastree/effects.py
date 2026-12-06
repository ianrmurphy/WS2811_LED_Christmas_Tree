"""Tree effects as functions of 3D position and time.

Each effect returns an (N, 3) float array of colours in 0..1, in "screen"
brightness terms: the preview shows them as-is, and the firmware applies
gamma before sending them to the LEDs so the two look alike.

The firmware (firmware/src/effects.cpp) implements the same effects, in the
same order and with the same constants. If you change one, change the other.
"""
from __future__ import annotations

import numpy as np

from .geometry import Tree
from .noise import fbm

TAU = 2 * np.pi


# ---------------------------------------------------------------- helpers
def smoothstep(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def hsv(h, s=1.0, v=1.0) -> np.ndarray:
    """Vectorised HSV -> RGB (standard 'spectrum' HSV, hue in turns)."""
    h = np.mod(np.asarray(h, dtype=float), 1.0)
    s = np.broadcast_to(np.asarray(s, dtype=float), h.shape)
    v = np.broadcast_to(np.asarray(v, dtype=float), h.shape)
    i = np.floor(h * 6.0)
    f = h * 6.0 - i
    p, q, t = v * (1 - s), v * (1 - s * f), v * (1 - s * (1 - f))
    i = i.astype(int) % 6
    r = np.choose(i, [v, q, p, p, t, v])
    g = np.choose(i, [t, v, v, q, p, p])
    b = np.choose(i, [p, p, t, v, v, q])
    return np.stack([r, g, b], axis=-1)


def solid(tree: Tree, rgb) -> np.ndarray:
    return np.tile(np.asarray(rgb, dtype=float), (tree.n, 1))


def wrap_angle(a):
    return (a + np.pi) % TAU - np.pi


def dist_to(tree: Tree, p) -> np.ndarray:
    return np.linalg.norm(tree.xyz - np.asarray(p, dtype=float), axis=1)


# ---------------------------------------------------------------- effects
class Effect:
    name = "Effect"
    in_cycle = True   # include in the automatic playlist

    def __init__(self, tree: Tree, seed: int | None = None):
        self.tree = tree
        self.rng = np.random.default_rng(seed)

    def frame(self, t: float, dt: float) -> np.ndarray:
        raise NotImplementedError


class WarmWhite(Effect):
    """Classic warm-white tree with a slow, gentle shimmer."""
    name = "Warm White"

    def __init__(self, tree, seed=None):
        super().__init__(tree, seed)
        self.phase = self.rng.uniform(0, TAU, tree.n)
        self.speed = self.rng.uniform(0.4, 1.3, tree.n)

    def frame(self, t, dt):
        s = 0.5 + 0.5 * np.sin(t * self.speed + self.phase)
        b = 0.45 + 0.55 * s ** 3
        return np.outer(b, [1.0, 0.55, 0.16])


class RotatingPlane(Effect):
    """Matt Parker's classic: two colours split by a plane turning through the trunk."""
    name = "Rotating Plane"

    def frame(self, t, dt):
        tr = self.tree
        a, tilt = 0.9 * t, 0.45 * np.sin(0.37 * t)
        nx, ny, nz = np.cos(a) * np.cos(tilt), np.sin(a) * np.cos(tilt), np.sin(tilt)
        d = nx * tr.x + ny * tr.y + nz * (tr.z - 0.5 * tr.zmax)
        m = smoothstep(-0.12, 0.12, d)[:, None]
        hue = 0.04 * t
        c1, c2 = hsv(np.array(hue)), hsv(np.array(hue + 0.5))
        return c2 * (1 - m) + c1 * m


class CandyCane(Effect):
    """Red and white stripes spiralling up the tree."""
    name = "Candy Cane"

    def frame(self, t, dt):
        tr = self.tree
        m = smoothstep(-0.25, 0.25, np.sin(3 * tr.theta + 16 * tr.h - 2.4 * t))[:, None]
        return np.array([0.85, 0.85, 0.85]) * (1 - m) + np.array([1.0, 0.0, 0.0]) * m


class RisingRainbow(Effect):
    """Hue follows height and scrolls upwards."""
    name = "Rising Rainbow"

    def frame(self, t, dt):
        tr = self.tree
        return hsv(0.9 * tr.h - 0.12 * t + 0.05 * np.sin(tr.theta + t))


class Fireworks(Effect):
    """Rockets climb the tree and burst into expanding, fading spheres."""
    name = "Fireworks"

    def __init__(self, tree, seed=None):
        super().__init__(tree, seed)
        self.rockets = []
        self.next_spawn = 0.0

    def frame(self, t, dt):
        tr = self.tree
        out = solid(tr, [0.02, 0.02, 0.06])
        if t >= self.next_spawn:
            ang, rad = self.rng.uniform(0, TAU), self.rng.uniform(0, 0.3)
            self.rockets.append(dict(
                x=rad * np.cos(ang), y=rad * np.sin(ang), t0=t,
                zb=self.rng.uniform(0.45, 0.9) * tr.zmax, hue=self.rng.uniform(), tb=None))
            self.next_spawn = t + self.rng.uniform(0.6, 1.6)
        alive = []
        for r in self.rockets:
            zr = (t - r["t0"]) * 0.9 * tr.zmax
            if r["tb"] is None and zr >= r["zb"]:
                r["tb"] = t
            if r["tb"] is None:
                d = dist_to(tr, (r["x"], r["y"], zr))
                out += np.outer(np.exp(-(d / 0.16) ** 2), [1.0, 0.8, 0.5])
                alive.append(r)
                continue
            age = t - r["tb"]
            if age > 2.5:
                continue
            d = dist_to(tr, (r["x"], r["y"], r["zb"]))
            radius = 0.85 * (1 - np.exp(-3.2 * age))
            shell = 1.4 * np.exp(-((d - radius) / 0.15) ** 2) * np.exp(-1.3 * age)
            out += shell[:, None] * hsv(np.array(r["hue"]))
            alive.append(r)
        self.rockets = alive
        return np.clip(out, 0, 1)


class Snowfall(Effect):
    """Flakes fall through the tree and settle at the bottom, then melt away."""
    name = "Snowfall"
    FLAKES = 18

    def __init__(self, tree, seed=None):
        super().__init__(tree, seed)
        self.flakes = [self._new_flake(self.rng.uniform(0, 1.1) * tree.zmax) for _ in range(self.FLAKES)]
        self.level, self.melting = 0.0, False

    def _new_flake(self, z):
        zmax = self.tree.zmax
        ang = self.rng.uniform(0, TAU)
        rad = np.sqrt(self.rng.uniform()) * 0.9 * max(0.1, 1 - min(z, zmax) / zmax)
        return dict(x=rad * np.cos(ang), y=rad * np.sin(ang), z=z,
                    vz=self.rng.uniform(0.18, 0.35) * zmax, ph=self.rng.uniform(0, TAU))

    def frame(self, t, dt):
        tr, zmax = self.tree, self.tree.zmax
        out = solid(tr, [0.0, 0.0, 0.09])
        for i, f in enumerate(self.flakes):
            f["z"] -= f["vz"] * dt
            if f["z"] < self.level:
                if not self.melting:
                    self.level = min(self.level + 0.006 * zmax, 0.22 * zmax)
                    self.melting = self.level >= 0.22 * zmax
                self.flakes[i] = f = self._new_flake(1.05 * zmax)
            p = (f["x"] + 0.06 * np.sin(1.3 * t + f["ph"]), f["y"], f["z"])
            out += np.outer(np.exp(-(dist_to(tr, p) / 0.13) ** 2), [0.9, 0.95, 1.0])
        if self.melting:
            self.level = max(0.0, self.level - 0.03 * zmax * dt)
            self.melting = self.level > 0.0
        ground = 0.55 * smoothstep(self.level + 0.04 * zmax, self.level - 0.02 * zmax, tr.z)
        if self.level <= 0.0:
            ground[:] = 0.0
        out += np.outer(ground, [0.8, 0.85, 1.0])
        return np.clip(out, 0, 1)


class Fire(Effect):
    """3D noise rising through the tree: hot at the base, flickering out higher up."""
    name = "Fire"

    def frame(self, t, dt):
        tr = self.tree
        n = fbm(1.6 * tr.x, 1.6 * tr.y, 1.6 * tr.z - 1.7 * t)
        heat = np.clip(1.35 * n - 0.7 * tr.h + 0.2, 0, 1)
        return np.stack([np.clip(3 * heat, 0, 1),
                         np.clip(3 * heat - 1.1, 0, 1) * 0.85,
                         np.clip(3 * heat - 2.3, 0, 1) * 0.6], axis=1)


class Lighthouse(Effect):
    """A warm beam sweeps round a dim green tree, with a glowing star on top."""
    name = "Lighthouse"

    def frame(self, t, dt):
        tr = self.tree
        beam = np.exp(-(wrap_angle(tr.theta - 1.3 * t) / 0.45) ** 2)
        star = smoothstep(0.88, 0.97, tr.h) * (0.75 + 0.25 * np.sin(6 * t))
        out = (solid(tr, [0.0, 0.12, 0.03])
               + np.outer(beam, [1.0, 0.85, 0.6])
               + np.outer(star, [1.0, 0.65, 0.1]))
        return np.clip(out, 0, 1)


class GiftRibbon(Effect):
    """Gold ribbons crossing over a red tree, like a wrapped present, slowly turning."""
    name = "Gift Ribbon"

    def frame(self, t, dt):
        tr = self.tree
        a, w = 0.45 * t, 0.16
        d1 = np.abs(-tr.x * np.sin(a) + tr.y * np.cos(a))
        d2 = np.abs(tr.x * np.cos(a) + tr.y * np.sin(a))
        rib = np.maximum(smoothstep(w, 0.5 * w, d1), smoothstep(w, 0.5 * w, d2))[:, None]
        return np.array([0.7, 0.0, 0.02]) * (1 - rib) + np.array([1.0, 0.62, 0.08]) * rib


class Shockwave(Effect):
    """Coloured shells pulse outwards from the middle of the tree."""
    name = "Shockwave"
    PERIOD, LIFE = 1.2, 3.5

    def frame(self, t, dt):
        tr = self.tree
        d = dist_to(tr, (0.0, 0.0, 0.35 * tr.zmax))
        out = np.zeros((tr.n, 3))
        for k in range(int(np.floor((t - self.LIFE) / self.PERIOD)), int(np.floor(t / self.PERIOD)) + 1):
            age = t - k * self.PERIOD
            if 0 <= age < self.LIFE:
                i = np.exp(-((d - 0.9 * age) / 0.18) ** 2) * np.exp(-0.6 * age)
                out += i[:, None] * hsv(np.array(0.13 * k))
        return np.clip(out, 0, 1)


class Twinkle(Effect):
    """Random LEDs flash and fade in gold, white, red and blue over dark green."""
    name = "Twinkle"
    PALETTE = np.array([[1.0, 0.75, 0.3], [1.0, 1.0, 1.0], [1.0, 0.1, 0.05], [0.2, 0.35, 1.0]])

    def __init__(self, tree, seed=None):
        super().__init__(tree, seed)
        self.age = np.full(tree.n, 99.0)
        self.col = self.rng.integers(0, len(self.PALETTE), tree.n)

    def frame(self, t, dt):
        flash = self.rng.random(self.tree.n) < 0.6 * dt
        self.age[flash] = 0.0
        self.col[flash] = self.rng.integers(0, len(self.PALETTE), flash.sum())
        out = solid(self.tree, [0.0, 0.09, 0.0]) + self.PALETTE[self.col] * np.exp(-3.0 * self.age)[:, None]
        self.age += dt
        return np.clip(out, 0, 1)


class Scanner(Effect):
    """A glowing horizontal slice glides up and down the tree."""
    name = "Scanner"

    def frame(self, t, dt):
        tr = self.tree
        zs = tr.zmax * (0.5 + 0.55 * np.sin(0.8 * t))
        i = np.exp(-((tr.z - zs) / (0.07 * tr.zmax)) ** 2)
        out = solid(tr, [0.05, 0.0, 0.08]) + hsv(0.08 * t + 0.3 * tr.h) * i[:, None]
        return np.clip(out, 0, 1)


class BringUp(Effect):
    """Wiring check by strip index: LED 0 red, 1 green, 2 blue (so you can see
    the colour order), every 10th dim white, every 50th bright white, and a
    white dot chasing along the strip. Not part of the playlist."""
    name = "Bring-up Test"
    in_cycle = False

    def frame(self, t, dt):
        n = self.tree.n
        idx = np.arange(n)
        out = np.zeros((n, 3))
        out[idx % 10 == 0] = 0.25
        out[idx % 50 == 0] = 0.8
        out[int(t * 30) % n] = 1.0
        out[0], out[1], out[2] = [1, 0, 0], [0, 1, 0], [0, 0, 1]
        return out


class QuadrantTest(Effect):
    """Mapping check: lights each quarter of the tree, seen from above, in turn
    for 2 s, then all four together. "Front" is the side that faced the camera
    for view 0. Going anticlockwise seen from above: front red, right green
    (on the camera's right), back blue, left yellow. Not part of the playlist."""
    name = "Quadrant Test"
    in_cycle = False
    COLOURS = np.array([[1, 0, 0], [0, 1, 0], [0, 0, 1], [1, 0.7, 0]])  # front, right, back, left

    def frame(self, t, dt):
        # front is -y (towards the camera), right +x, back +y, left -x
        q = np.floor((self.tree.theta + 0.75 * np.pi) / (0.5 * np.pi)).astype(int) % 4
        phase = int(np.floor(t / 2.0)) % 5
        out = self.COLOURS[q].astype(float)
        if phase < 4:
            out[q != phase] = 0.0
        return out


# Same order as the firmware's effect list (the web UI uses these indices).
EFFECTS = [WarmWhite, RotatingPlane, CandyCane, RisingRainbow, Fireworks, Snowfall,
           Fire, Lighthouse, GiftRibbon, Shockwave, Twinkle, Scanner, BringUp, QuadrantTest]


def by_name(name: str) -> type[Effect]:
    key = name.lower().replace(" ", "").replace("-", "").replace("_", "")
    for cls in EFFECTS:
        if key in (cls.name.lower().replace(" ", "").replace("-", ""), cls.__name__.lower()):
            return cls
    raise KeyError(f"unknown effect {name!r}; choose from: " + ", ".join(c.__name__ for c in EFFECTS))
