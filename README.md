# WS2811 LED Christmas Tree

A 300-LED WS2811 strip on a Christmas tree, driven by an ESP32, with effects
that know where every LED is in 3D.

![One frame of each effect, rendered on a simulated tree](docs/img/effects.png)

The idea combines two projects:

- **Matt Parker's [xmastree2021](https://github.com/standupmaths/xmastree2021).**
  Photograph the tree with one LED lit at a time, work out each LED's 3D
  position, then write effects as functions of *position and time* instead of
  position along the strip. The strip can then go on the tree any way that
  looks good, and a rotating plane, a rising rainbow or an expanding sphere
  still draws correctly across the whole tree.
- **PlummersSoftwareLLC's [NightDriverStrip](https://github.com/PlummersSoftwareLLC/NightDriverStrip).**
  An ESP32 with effect classes, a web page to control it, and a TCP socket
  (port 49152) that accepts colour frames streamed from a PC. This repo's
  firmware speaks the same frame protocol, so the PC tools here should also
  work with stock NightDriverStrip (not yet tried).

## What's here

| Path | What it is |
|---|---|
| `firmware/` | ESP32 firmware (PlatformIO, FastLED). 12 effects plus a wiring test, crossfades, current limiting, web page, NightDriver-compatible stream socket, over-the-air updates, optional daily on/off schedule. |
| `tools/map_capture.py`, `tools/map_solve.py` | Map the tree with a webcam: light each LED, find it in four views, solve for 3D positions. |
| `tools/gen_header.py` | Put the mapped coordinates into the firmware. |
| `tools/preview.py` | Render effects to a GIF or contact sheet without the tree. |
| `tools/stream.py` | Run the Python effects on a PC and stream them to the tree (WiFi or USB). |
| `tools/usb_check.py` | Checks the tree receives frames over USB, and says what's wrong if not. |
| `tools/csv_tools.py` | Export, remap and play animations in Matt's CSV format, including ones made for his 500-LED tree. |
| `tools/xmastree/` | The Python package behind the tools: geometry, effects, mapping, protocol. |
| `coords/synthetic_300.csv` | Placeholder coordinates (a strip spiralled round a cone). The firmware uses these until you map your tree. |
| `docs/` | [Hardware and wiring](docs/hardware.md), [installing PlatformIO](docs/platformio.md), [mapping step by step](docs/mapping.md). |

## Getting started

1. **Wire it up.** See [docs/hardware.md](docs/hardware.md). The short version:
   ESP32 board with a built-in 5V level shifter (Adafruit Sparkle Motion or
   QuinLED Dig-Uno v4), 12V supply to the strip with power injected at the
   start, middle and end, all grounds joined.

2. **Install the tools.** You need PlatformIO (step-by-step guide:
   [docs/platformio.md](docs/platformio.md)) and Python 3.10+:
   ```bash
   pip install -r tools/requirements.txt
   ```

3. **Flash the firmware.** Copy `firmware/include/secrets.example.h` to
   `firmware/include/secrets.h`, add your WiFi details, then build and upload
   for your board (`sparkle_motion`, `quinled_dig_uno_v4` or `esp32dev`):
   ```bash
   cd firmware
   pio run -e sparkle_motion -t upload
   ```
   Open http://xmastree.local/ (or the IP address shown in `pio device monitor`).
   If it can't join your WiFi, it starts its own network called `XmasTree`
   (password `merryxmas`); join that and open http://192.168.4.1/.

4. **Check the wiring.** Choose **Bring-up Test** on the web page. LED 0 should be
   red, 1 green, 2 blue. If the colours are swapped, change `LED_COLOR_ORDER` in
   `firmware/platformio.ini` (for example `BRG`). If each colour lights three
   LEDs, your strip has one chip per three LEDs, so it has 100 addressable
   pixels, not 300. Map 100 (`--leds 100`).

5. **Map the tree.** Follow [docs/mapping.md](docs/mapping.md), about 10 minutes with
   a webcam. Then:
   ```bash
   python tools/map_solve.py mapping/ --out coords/tree.csv
   python tools/gen_header.py coords/tree.csv
   cd firmware && pio run -e sparkle_motion_ota -t upload
   ```

The effects run on the synthetic coordinates before you map, but they only
line up properly once the real positions are in.

## Effects

| # | Effect | |
|---|---|---|
| 0 | Warm White | Classic warm white with a slow, gentle shimmer |
| 1 | Rotating Plane | Two colours split by a plane turning through the trunk (Matt's classic) |
| 2 | Candy Cane | Red and white stripes spiralling up the tree |
| 3 | Rising Rainbow | Hue follows height and scrolls upwards |
| 4 | Fireworks | Rockets climb the tree and burst into expanding spheres |
| 5 | Snowfall | Flakes fall through the tree, settle at the bottom, then melt |
| 6 | Fire | 3D noise flames, hot at the base |
| 7 | Lighthouse | A beam sweeps round a dim green tree with a star on top |
| 8 | Gift Ribbon | Gold ribbons crossing a red tree like a wrapped present |
| 9 | Shockwave | Coloured shells pulse outward from the middle |
| 10 | Twinkle | Random flashes of gold, white, red and blue over dark green |
| 11 | Scanner | A glowing horizontal slice glides up and down |
| 12 | Bring-up Test | Wiring check by strip index; not in the default playlist |
| 13 | Quadrant Test | Mapping check: front red, right green, back blue, left yellow, one at a time, then all four; not in the default playlist |
| 14 | Vertical Stripes | Eight vertical stripes in opposite colours turning round the trunk |
| 15 | Six Sectors | The tree sliced like a cake into six, seen from above: slices light one at a time round from the front, then all spin |
| 16 | Eight Sectors | The same with eight slices |
| 17 | Plane Sweep | A sheet of light passes left to right (red), front to back (green), then bottom to top (blue) |
| 18 | Checkerboard | Red and green squares wrapped round the tree, turning and rising |
| 19 | Orbits | Three glowing balls circle the tree at different heights, speeds and directions |

The web page lets you pick an effect, set the brightness, switch on and off,
and choose how often the playlist moves on. The same controls are available
as a small JSON API (see `firmware/src/webui.h`), for home automation.

**Without WiFi:** the same controls work over USB. Run `pio device monitor`
and type `help`. Commands include `list`, `effect candy cane`,
`brightness 80`, `on`, `off` and `cycle 90`. `playlist` chooses which
effects the automatic show uses, e.g. `playlist 0 2 5-8`, `playlist remove fireworks`
or `playlist default` (everything except the two tests); it's saved to flash. To turn WiFi off completely,
build the `sparkle_motion_usb` environment.

The Python tools work over USB too: give them the serial port with `--port`
instead of `--host`, after closing the serial monitor. For example:

```bash
python tools/map_capture.py --port COM5 --view 0
```

```bash
python tools/stream.py --port /dev/ttyUSB0 --effect fire
```

## Writing new effects

Effects are easiest to develop in Python and then port:

1. Add a class to `tools/xmastree/effects.py`. Each LED's `x, y, z` (GIFT
   units), `r` (distance from trunk), `theta` (angle round the trunk) and `h`
   (height 0–1) are available as arrays on `self.tree`.
2. Preview it: `python tools/preview.py --effect "My Effect" --out my.gif`,
   or stream it to the tree: `python tools/stream.py --effect "My Effect"`.
3. Port it to `firmware/src/effects.cpp` with the same maths, in the same
   position in the list. `tools/tests/test_firmware_parity.py` builds the C++
   on your PC and checks stateless effects match the Python frame for frame.

## Tests

```bash
python -m pytest tools/tests
```

The tests compile the firmware's effects and stream parser with `g++` and
compare them with the Python versions. They also run the whole mapping
pipeline on a simulated tree and camera: hidden LEDs, stray reflections, and
OpenCV detection on rendered images.

## Status

The firmware builds for all three board environments, and the tools and tests
pass. None of it has been run on real hardware yet. Expect to adjust
`LED_COLOR_ORDER`, `MAX_MILLIAMPS` and `MA_PER_CHANNEL` for your strip, and
possibly the camera settings for mapping.

## Credits

- Matt Parker ([standupmaths/xmastree2021](https://github.com/standupmaths/xmastree2021)):
  the GIFT coordinate convention, the CSV animation format, and the
  photograph-each-LED mapping method.
- Dave Plummer and contributors ([PlummersSoftwareLLC](https://github.com/PlummersSoftwareLLC)):
  the NightDriver colour-data protocol and the overall firmware design.

This repo is an independent implementation, not affiliated with either project.
