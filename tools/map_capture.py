#!/usr/bin/env python3
"""Step 1 of mapping: light each LED in turn and find it in the webcam image.

Run once per view. Between runs, turn the tree a quarter turn ANTICLOCKWISE
(seen from above) and keep the camera where it is:

    python tools/map_capture.py --host xmastree.local --view 0
    python tools/map_capture.py --host xmastree.local --view 90
    python tools/map_capture.py --host xmastree.local --view 180
    python tools/map_capture.py --host xmastree.local --view 270

Without WiFi, use the USB cable instead of --host (close the serial monitor
first, as only one program can use the port):

    python tools/map_capture.py --port COM5 --view 0            # Windows
    python tools/map_capture.py --port /dev/ttyUSB0 --view 0    # Linux/macOS

Each run writes mapping/view_<angle>.csv (LED index, pixel position, brightness)
and mapping/view_<angle>.jpg (the detected points drawn on a photo, so you can
check them). Then run map_solve.py.

Tips: dark room, whole tree in frame, camera at about half the tree's height,
auto-exposure off if your camera allows it (see --exposure).

Try it without a tree:  python tools/map_capture.py --simulate --view 0
"""
from __future__ import annotations

import argparse
import time
from pathlib import Path

import numpy as np

from xmastree.geometry import firmware_led_count
from xmastree.link import add_link_args, describe, open_link
from xmastree.mapping import SimRig, save_view


def find_peak(gray: np.ndarray, dark: np.ndarray, cv2) -> tuple[float, float, float]:
    diff = cv2.subtract(cv2.GaussianBlur(gray, (21, 21), 0), dark)
    _, peak, _, (u, v) = cv2.minMaxLoc(diff)
    return float(u), float(v), float(peak)


class Camera:
    def __init__(self, index: int, exposure: float | None, cv2):
        self.cv2 = cv2
        self.cap = cv2.VideoCapture(index)
        if not self.cap.isOpened():
            raise SystemExit(f"could not open camera {index}")
        if exposure is not None:
            self.cap.set(cv2.CAP_PROP_AUTO_EXPOSURE, 0.25)  # manual mode on many drivers
            self.cap.set(cv2.CAP_PROP_EXPOSURE, exposure)

    def grab(self, flush: int = 3) -> np.ndarray:
        frame = None
        for _ in range(flush + 1):  # drop frames buffered before the LED changed
            ok, frame = self.cap.read()
            if not ok:
                raise SystemExit("camera read failed")
        return frame

    def gray(self) -> np.ndarray:
        return self.cv2.cvtColor(self.grab(), self.cv2.COLOR_BGR2GRAY)


class SimSetup:
    """Stand-in for the tree and camera, using a synthetic tree."""

    def __init__(self, n: int, angle: int):
        from xmastree.geometry import synthetic_tree
        self.rig, self.angle, self.n = SimRig(synthetic_tree(n)), angle, n
        self.lit = np.zeros(n, bool)

    def send(self, rgb):
        self.lit = np.asarray(rgb).reshape(-1, 3).max(axis=1) > 0

    def gray(self):
        return self.rig.image(self.angle, self.lit)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--view", type=int, required=True, choices=[0, 90, 180, 270])
    add_link_args(ap)
    ap.add_argument("--leds", type=int, default=firmware_led_count(),
                    help="number of addressable pixels (default %(default)s, from the firmware)")
    ap.add_argument("--camera", type=int, default=0, help="OpenCV camera index")
    ap.add_argument("--exposure", type=float, help="manual exposure value (driver specific, e.g. -6)")
    ap.add_argument("--level", type=int, default=160, help="brightness of the lit LED, 0-255")
    ap.add_argument("--settle", type=float, default=0.12, help="seconds to wait after lighting an LED")
    ap.add_argument("--out", default="mapping", help="output folder")
    ap.add_argument("--simulate", action="store_true", help="use a synthetic tree and camera")
    args = ap.parse_args()

    import cv2  # imported here so the rest of the tools work without OpenCV

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    n = args.leds
    off = np.zeros((n, 3), np.uint8)

    if args.simulate:
        sim = SimSetup(n, args.view)
        send, gray, settle, close = sim.send, sim.gray, 0.0, (lambda: None)
    else:
        client = open_link(args)
        print(f"connecting to {describe(args)}")
        client.connect()
        cam = Camera(args.camera, args.exposure, cv2)
        send, gray, settle, close = client.send, cam.gray, args.settle, client.close

    try:
        send(off)
        time.sleep(settle * 3)
        dark = cv2.GaussianBlur(np.max([gray() for _ in range(3)], axis=0), (21, 21), 0)
        rows = []
        t0 = time.time()
        for i in range(n):
            frame = off.copy()
            frame[i] = args.level
            send(frame)
            time.sleep(settle)
            u, v, peak = find_peak(gray(), dark, cv2)
            rows.append((i, u, v, peak))
            if i % 25 == 0 or i == n - 1:
                print(f"  LED {i:4d}: ({u:6.0f}, {v:6.0f}) brightness {peak:5.0f}   [{time.time() - t0:5.1f}s]")
        send(np.full((n, 3), 40, np.uint8))
        time.sleep(settle * 3)
        photo = cv2.cvtColor(gray(), cv2.COLOR_GRAY2BGR)
        send(off)
    finally:
        close()

    csv_path = out / f"view_{args.view}.csv"
    save_view(csv_path, rows)
    peaks = np.array([r[3] for r in rows])
    weak = peaks < 0.35 * np.median(peaks)
    for i, u, v, p in rows:
        colour = (0, 0, 255) if weak[i] else (0, 255, 0)
        cv2.circle(photo, (int(u), int(v)), 5, colour, 1)
        if i % 25 == 0:
            cv2.putText(photo, str(i), (int(u) + 6, int(v)), cv2.FONT_HERSHEY_SIMPLEX, 0.4, (255, 255, 0), 1)
    cv2.imwrite(str(out / f"view_{args.view}.jpg"), photo)
    print(f"wrote {csv_path} and view_{args.view}.jpg: {int((~weak).sum())} of {n} LEDs clearly seen "
          f"(red circles in the photo are dim, probably hidden behind branches)")


if __name__ == "__main__":
    main()
