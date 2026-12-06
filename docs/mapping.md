# Mapping the tree

The goal is a file with each LED's 3D position, `coords/tree.csv`. It takes
about ten minutes with a webcam and a laptop on the same WiFi as the tree.

## How it works

The laptop streams frames to the tree (the same socket the stream tools
use), lighting one LED at a time, and finds the brightest spot in each
webcam image. Doing that from four sides gives each LED's position from the
front and from the side. This is the method from Matt Parker's xmastree
projects.

The solver uses the strip's fixed LED spacing as a check. Each LED must sit
close to its neighbours. When one doesn't, usually because it was hidden
behind branches and the camera saw a reflection, it is replaced by a point
between its neighbours.

## Set up

- **A dark room.** Turn off other lights.
- **Camera on a tripod** (or a pile of books), at about half the tree's height,
  far enough back that the whole tree is in frame with a little space around it.
- **Don't move the camera** between views. Turn the tree instead: a turntable
  or lazy Susan under the stand makes this easy.
- **Turn off auto-exposure** if you can. A dim, fixed exposure gives sharp spots.
  Try `--exposure -6` (the value depends on your camera driver).
- Install OpenCV: `pip install -r tools/requirements.txt`.

Try a dry run first, with a simulated tree and camera:

```bash
python tools/map_capture.py --simulate --view 0 --out mapping-test
```

## Capture

Start with the tree's "front" facing the camera:

```bash
python tools/map_capture.py --host xmastree.local --view 0
```

Turn the tree **a quarter turn anticlockwise** (seen from above), then:

```bash
python tools/map_capture.py --host xmastree.local --view 90
```

Repeat for `--view 180` and `--view 270`.

Each run takes about a minute. It writes `mapping/view_<angle>.csv` and
`mapping/view_<angle>.jpg`. Look at the JPG: green circles are LEDs seen
clearly, red ones were dim (probably behind branches). Plenty of red is
normal, since every LED only needs to be seen clearly from one side.

Useful options:

- `--leds 100` if your strip has one chip per three LEDs.
- `--camera 1` to choose a different webcam.
- `--settle 0.2` if spots are smeared or picked up from the previous LED (a slow camera).
- `--level 255` if spots are too faint; `--level 80` if they bloom into big blobs.

## Solve

```bash
python tools/map_solve.py mapping/ --out coords/tree.csv
```

It prints a summary, including how many LEDs were seen per view and how many
were fixed, and writes `coords/tree.png`, a front view and a top view with
points coloured by position along the strip:

- **Front view:** a cone, colours changing smoothly from the bottom up.
- **Top view:** rings or a spiral, not a straight line.
- If the result is a mirror image, you turned the tree clockwise. Add `--mirror`.
- If lots of LEDs are fixed or the shape is messy, recapture the worst view
  with a darker exposure. Or lower `--min-brightness` (default 0.35) to accept
  dimmer detections.

## Use the coordinates

```bash
python tools/gen_header.py coords/tree.csv
cd firmware && pio run -e sparkle_motion_stick_ota -t upload
```

(Use your board's environment; the `_ota` one uploads over WiFi.)

The Python tools accept the same file: `--coords coords/tree.csv` on
`preview.py`, `stream.py` and `csv_tools.py`.

## Coordinate convention

The coordinates follow Matt Parker's GIFT convention. The trunk is the z axis,
x and y run from about −1 to 1 (base radius = 1), and z starts at 0 at the
lowest LED and goes up in the same units. That makes it compatible with tools
written for his trees, such as the MPTree browser viewer.
