# Hardware and wiring

For a 12V WS2811 strip with 5V data.

## Controller boards

Both boards below have the 3.3V→5V level shifter built in, so the data line
needs no extra parts.

| | Adafruit Sparkle Motion Stick | QuinLED Dig-Uno v4 |
|---|---|---|
| Firmware environment | `sparkle_motion_stick` | `quinled_dig_uno_v4` |
| Data pin | GPIO21 | GPIO2 (LED1; LED2 is GPIO4) |
| Board power | **5V only**, from its USB-A plug | 5–24V, so it runs off the 12V supply |
| Power supplies | Two: USB 5V for the board, 12V for the strip | One |

Any other ESP32 works with the `esp32dev` environment (GPIO16) and a
74AHCT125 level shifter powered from 5V on the data line.

## Wiring: Sparkle Motion Stick

```
USB charger (5V) ──USB-A──▶ Sparkle Motion Stick ── DATA (GPIO21) ──────────▶ strip DIN
                                                  └── GND ─────────────┬─────▶ strip GND
12V PSU ── fused +12V ─────────────────────────────────────────────────┼─────▶ strip +12V (start / middle / end)
        └── GND ───────────────────────────────────────────────────────┘
                     Stick's + terminal: leave it unconnected
```

- **Never connect the Stick's + terminal to the strip.** It's tied to USB 5V,
  and 12V there will destroy the board, and possibly whatever is plugged into
  its USB.
- Join the grounds: Stick GND, strip GND and 12V PSU ground.
- For a single mains plug, power the Stick from a 12V-to-USB converter (car
  type) run off the same PSU.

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
To measure it, set brightness to maximum on the web page, then light ten
pixels at full white from a PC:

```bash
python tools/stream.py --host xmastree.local --white 10
```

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
