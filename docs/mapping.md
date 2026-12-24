# Mapping the tree

The goal is a file with each LED's 3D position, `coords/tree.csv`. It takes
about ten minutes with a webcam and a laptop, connected to the tree over WiFi
or with the USB cable.

## How it works

The laptop streams frames to the tree (over WiFi, or over USB with
`--port`), lighting one LED at a time, and finds the brightest spot in each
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

### Over USB instead of WiFi

Plug the board into the laptop and use `--port` with its serial port in
place of `--host`:

```bash
python tools/map_capture.py --port COM5 --view 0
```

On Linux the port is usually `/dev/ttyUSB0` or `/dev/ttyACM0`, on macOS
`/dev/cu.usbserial-...` or `/dev/cu.wchusbserial...`. Use the same port
`pio device monitor` uses. To list them:

```bash
python -m serial.tools.list_ports
```

- **Close `pio device monitor` first.** Only one program can have the port
  open, and you'll get "could not open" otherwise.
- **If nothing lights**, run the check, which says what the board received:
  `python tools/usb_check.py --port COM5`
- The tool waits 2 seconds after opening the port, because some boards reset
  when the port opens.
- USB runs at 115200 baud, enough for about 35 frames a second at 100 pixels.
  Mapping needs far fewer than that.
- The lights stay under the laptop's control while frames arrive and go back
  to the normal effect 1.5 seconds after the last one.

Any of the firmware builds works, including `sparkle_motion_usb` with WiFi off.

Each run takes about a minute. It writes `mapping/view_<angle>.csv` and
`mapping/view_<angle>.jpg`. Look at the JPG: green circles are LEDs seen
clearly, red ones were dim (probably behind branches). Plenty of red is
normal, since every LED only needs to be seen clearly from one side.

Useful options:

- `--leds 100` to set the pixel count. It defaults to the count the firmware
  was built for (`TREE_NUM_LEDS` in `firmware/include/tree_coords.h`), which
  includes a second strip if there is one. `map_solve.py` reads the strip
  lengths from `config.h`, so it knows the jump from the top of one strip to
  the bottom of the next is real and not a mistake to fix.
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
cd firmware && pio run -e sparkle_motion_ota -t upload
```

(Use your board's environment; the `_ota` one uploads over WiFi.)

The Python tools accept the same file: `--coords coords/tree.csv` on
`preview.py`, `stream.py` and `csv_tools.py`.

### Check it with the Quadrant Test

Put the tree back the way it faced the camera for view 0, stand where the
camera was, and choose **Quadrant Test** (`effect quadrant` over USB). It
lights each quarter of the tree, seen from above, for 2 seconds, then all
four together:

| Order | Colour | Quarter |
|---|---|---|
| 1 | red | front, facing you |
| 2 | green | your right |
| 3 | blue | back |
| 4 | yellow | your left |

- **Each colour is a solid block** on its own side: the mapping is good.
- **Green on your left and yellow on your right:** the result is mirrored,
  usually because the tree was turned clockwise or the webcam mirrors its
  image. Re-run `map_solve.py` with `--mirror`.
- **Red at the back and blue at the front, right way round otherwise:** the
  tree has been turned since mapping. That's harmless, as the effects just
  start from a different side.
- **Colours speckled across sides:** some LEDs were placed wrongly. Look at
  `coords/tree.png` and the `mapping/view_*.jpg` photos for LEDs in odd
  places, and re-capture the worst view.

## Coordinate convention

The coordinates follow Matt Parker's GIFT convention. The trunk is the z axis,
x and y run from about −1 to 1 (base radius = 1), and z starts at 0 at the
lowest LED and goes up in the same units. That makes it compatible with tools
written for his trees, such as the MPTree browser viewer.
