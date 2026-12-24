# Hardware and wiring

For a 12V WS2811 strip with 5V data.

## Controller boards

Both boards below have the 3.3V→5V level shifter built in, so the data line
needs no extra parts.

| | Adafruit Sparkle Motion | QuinLED Dig-Uno v4 |
|---|---|---|
| Firmware environment | `sparkle_motion` | `quinled_dig_uno_v4` |
| Data pin | GPIO21 (terminal labelled 21; 22 and 19 are spare) | GPIO2 (LED1; LED2 is GPIO4) |
| Board power | Up to 24V on the barrel jack, so it runs off the 12V supply | 5–24V, so it runs off the 12V supply |
| Power supplies | One | One |

Any other ESP32 works with the `esp32dev` environment (GPIO16) and a
74AHCT125 level shifter powered from 5V on the data line.

## Wiring: Sparkle Motion

```
12V PSU ──barrel jack (centre +)──▶ Sparkle Motion ── terminal 21: +12V, DATA, GND ──▶ strip start
   ├── fused +12V and GND ─────────────────────────────────────────────────────────▶ strip middle
   └── fused +12V and GND ─────────────────────────────────────────────────────────▶ strip end
```

- **12V goes into the barrel jack** (2.1 mm, centre positive). The board makes
  its own 3.3V, and the + on each output terminal carries the 12V on to the strip.
- **Everything through the board shares one 5 A resettable fuse.** 300 LEDs at
  full white need 6–7 A, so inject power at the middle and end straight from
  the PSU, and keep `MAX_MILLIAMPS` at 4000 or less (the default).
- **USB-C is for programming.** It can stay plugged into your laptop while the
  12V supply is connected. The board can also take 12V from a USB-C PD
  supply (set its voltage switch to 12V) instead of the barrel jack.
- Join all grounds back to the PSU.

## Wiring: QuinLED Dig-Uno v4

The 12V PSU powers the board, and the board's LED1 output (+12V, data, GND)
feeds the start of the strip. Still inject power at the middle and end
straight from the PSU, as below.

## Power

At full white, 300 LEDs on 12V draw about 6–7 A (about 70–90 W), however
the chips are arranged.

- **Inject power** at the start, middle and end of the strip. Use short, thick
  wires (18 AWG or heavier) from the PSU to each point, each with its own
  inline fuse (5 A).
- **PSU:** 12V, 5 A or more. Full white is rare; the firmware's current limit
  keeps the draw below `MAX_MILLIAMPS` (default 4000 mA).
- Put a 1000 µF capacitor across +12V and GND at the start of the strip.
- If the strip power also goes through the controller board (Dig-Uno, or the
  full-size Sparkle Motion), keep `MAX_MILLIAMPS` below that board's fuse rating.

The firmware estimates current from each frame's pixel values. To tune it,
set `MA_PER_CHANNEL` in `firmware/include/config.h` or `platformio.ini`.
To measure it, set brightness to maximum (web page, or `brightness 255` over
USB), then light ten pixels at full white from a PC:

```bash
python tools/stream.py --host xmastree.local --white 10
```

Over USB, use `--port COM5` (your board's port) in place of `--host` and close
the serial monitor first.

Read the PSU current, subtract the current with everything off, and divide
by 30 (10 pixels × 3 colours).

## Checking the strip

Select **Bring-up Test** on the web page:

- **LED 0 red, 1 green, 2 blue** means the colour order is right. If not, set
  `-DLED_COLOR_ORDER=` in `platformio.ini` to the order you see, for example
  `BRG` if LED 0 shows blue.
- **If each colour lights a group of three LEDs**, the strip has one WS2811 chip
  per three LEDs, so there are 100 addressable pixels. Map with `--leds 100`;
  the firmware takes its LED count from the coordinates file.
- **Every 10th pixel is dim white and every 50th bright**, and a white dot runs
  along the strip, so you can see where breaks or bad joints are.

## A second strip

The firmware handles two strips. Set the pixel count of each in
`firmware/include/config.h` (`STRIP1_LEDS` and `STRIP2_LEDS`, 100 each by
default), then run `python tools/gen_header.py coords/tree.csv` and upload.

Wire the second strip either way; the firmware drives both at once:

- **Chained:** its DATA IN to the first strip's DATA OUT (the far end), with
  12V and ground carried across too.
- **On the second output:** terminal **22** on the Sparkle Motion (LED2, GPIO 4,
  on the Dig-Uno), with its own 12V and ground from the board's terminals.

Both strips need the same colour order. Pixels `STRIP1_LEDS` onwards are the
second strip: in **Bring-up Test**, pixel 100 is the first bright white one on
the second strip, and the running dot carries on from one strip to the next.

**Power:** two 100-pixel strips can draw up to 12 A at full white, but the
current limit (`MAX_MILLIAMPS`, 4 A) covers both strips together, so the tree
dims a little sooner on bright, full-white effects. The Sparkle Motion's fuse
is 5 A. To raise the limit, feed the second strip's 12V straight from a
bigger supply (not through the board) and raise `MAX_MILLIAMPS` to match, still
keeping it at or below about 80% of the supply's rating.

The new pixels get placeholder positions until you map the tree again, which
maps both strips in one go: `--leds` defaults to the firmware's total.

## Placing the strip

Mapping makes the exact path unimportant, but a few things help:

- **Spiral from the base to the tip, moving in and out of the branches by
  10–20 cm.** LEDs at different depths make 3D effects look solid rather
  than painted on.
- **Twist the strip so the LEDs face outwards.**
- **Aim for 6–8 turns.** A 5 m strip (60 LEDs/m) only wraps about 2.5 times
  round a 6 ft tree, so horizontal bands look coarse. A 4–5 ft tree or a
  30 LEDs/m strip gives better coverage.
- **Keep the data wire from the board to the first LED under about 1 m.**
