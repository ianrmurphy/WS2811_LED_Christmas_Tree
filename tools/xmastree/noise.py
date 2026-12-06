"""3D value noise, written so the firmware (firmware/src/effects.cpp) can use
exactly the same integer hash and therefore produce the same pattern."""
from __future__ import annotations

import numpy as np

_M = np.uint64(0xFFFFFFFF)


def _u32(a) -> np.ndarray:
    # two's-complement wrap to 32 bits, like (uint32_t)int32 in C++
    return a.astype(np.int64).astype(np.uint64) & _M


def hash3(ix, iy, iz) -> np.ndarray:
    """Integer lattice hash -> float in [0, 1]. Mirrors hash3() in effects.cpp."""
    h = (_u32(ix) * np.uint64(374761393)
         + _u32(iy) * np.uint64(668265263)
         + _u32(iz) * np.uint64(1274126177)) & _M
    h = ((h ^ (h >> np.uint64(13))) * np.uint64(1103515245)) & _M
    h = h ^ (h >> np.uint64(16))
    return (h & np.uint64(0xFFFF)).astype(np.float64) / 65535.0


def _fade(f):
    return f * f * (3.0 - 2.0 * f)


def value_noise(x, y, z) -> np.ndarray:
    """Smooth noise in [0, 1], trilinearly interpolated between lattice points."""
    x, y, z = (np.asarray(v, dtype=np.float64) for v in (x, y, z))
    x0, y0, z0 = np.floor(x), np.floor(y), np.floor(z)
    fx, fy, fz = _fade(x - x0), _fade(y - y0), _fade(z - z0)
    ix, iy, iz = x0.astype(np.int64), y0.astype(np.int64), z0.astype(np.int64)

    def lerp(a, b, t):
        return a + (b - a) * t

    c = {}
    for dx in (0, 1):
        for dy in (0, 1):
            for dz in (0, 1):
                c[dx, dy, dz] = hash3(ix + dx, iy + dy, iz + dz)
    x00 = lerp(c[0, 0, 0], c[1, 0, 0], fx)
    x10 = lerp(c[0, 1, 0], c[1, 1, 0], fx)
    x01 = lerp(c[0, 0, 1], c[1, 0, 1], fx)
    x11 = lerp(c[0, 1, 1], c[1, 1, 1], fx)
    return lerp(lerp(x00, x10, fy), lerp(x01, x11, fy), fz)


def fbm(x, y, z) -> np.ndarray:
    """Two octaves of value noise; range roughly 0..1."""
    return 0.65 * value_noise(x, y, z) + 0.35 * value_noise(2 * x + 17.3, 2 * y + 17.3, 2 * z + 17.3)
