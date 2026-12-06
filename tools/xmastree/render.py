"""Render LED colours on the tree to images, so effects can be previewed
without the tree. Uses only numpy and Pillow."""
from __future__ import annotations

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from .geometry import Tree


def _kernel(radius: float, size: int) -> np.ndarray:
    yy, xx = np.mgrid[-size:size + 1, -size:size + 1]
    d2 = (xx ** 2 + yy ** 2) / radius ** 2
    return np.exp(-d2) + 0.25 * np.exp(-d2 / 9.0)  # bright core plus soft halo


class Renderer:
    """Orthographic view of the tree from the side, optionally turning slowly.
    LEDs are drawn as additive glows; ones on the far side are dimmer."""

    def __init__(self, tree: Tree, width: int = 300, height: int = 400, led_px: float = 2.2):
        self.tree, self.w, self.h = tree, width, height
        span_z = tree.zmax
        self.scale = 0.9 * min(height / span_z, width / 2.2)
        self.kernel = _kernel(led_px, int(np.ceil(led_px * 4)))

    def frame(self, colours: np.ndarray, view_angle: float = 0.0) -> Image.Image:
        t, k = self.tree, self.kernel
        ks = k.shape[0] // 2
        a = np.radians(view_angle)
        sx = t.x * np.cos(a) - t.y * np.sin(a)
        depth = t.x * np.sin(a) + t.y * np.cos(a)  # > 0 is the far side
        px = self.w / 2 + sx * self.scale
        py = self.h - (self.h - t.zmax * self.scale) / 2 - t.z * self.scale
        dim = np.where(depth > 0, 0.45, 1.0)

        img = np.zeros((self.h + 2 * ks, self.w + 2 * ks, 3))
        cols = np.clip(colours, 0, 1) * dim[:, None]
        for i in np.argsort(-depth):
            xi, yi = int(round(px[i])) + ks, int(round(py[i])) + ks
            if ks <= xi < self.w + ks and ks <= yi < self.h + ks:
                img[yi - ks:yi + ks + 1, xi - ks:xi + ks + 1] += k[:, :, None] * cols[i]
        img = img[ks:-ks, ks:-ks]
        bg = np.array([0.03, 0.04, 0.05])
        out = np.clip(bg + img, 0, 1)
        return Image.fromarray((out * 255).astype(np.uint8))


def contact_sheet(tiles: list[tuple[str, Image.Image]], cols: int = 4) -> Image.Image:
    """Grid of labelled frames."""
    tw, th = tiles[0][1].size
    label_h = 26
    rows = (len(tiles) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * tw, rows * (th + label_h)), (8, 10, 12))
    draw = ImageDraw.Draw(sheet)
    try:
        font = ImageFont.load_default(size=16)
    except TypeError:  # older Pillow
        font = ImageFont.load_default()
    for k, (name, img) in enumerate(tiles):
        x, y = (k % cols) * tw, (k // cols) * (th + label_h)
        sheet.paste(img, (x, y + label_h))
        draw.text((x + 8, y + 5), name, fill=(225, 232, 226), font=font)
    return sheet
