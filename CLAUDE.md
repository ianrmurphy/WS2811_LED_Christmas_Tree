# Notes for Claude

## Git rules

- **Never delete a branch, local or remote, unless the user explicitly asks
  for that branch to be deleted.** This includes after merging: merge, then
  leave the source branch in place. Don't use `git push --delete`,
  `git push origin :branch`, `git branch -D`, or PR options that delete the
  head branch on merge, unless instructed.
- `main` and `tree-starter` are both kept long term.
- Don't commit `firmware/include/secrets.h` (WiFi and OTA passwords).

## Project

- Firmware: PlatformIO project in `firmware/`. The user's board is an Adafruit
  Sparkle Motion with no WiFi antenna, so it's controlled and streamed to over
  USB: build `sparkle_motion_usb`. Two strips of 100 pixels each (12V WS2811,
  three LEDs per chip), colour order BRG: `STRIP1_LEDS`/`STRIP2_LEDS` in
  `config.h`. All 200 pixels go out on GPIO 21 and the second strip's also on
  GPIO 22, so it works chained or on its own output.
- `BRIGHTNESS_SCALE` (config.h, default 1.0) can scale all output at build
  time, e.g. `-DBRIGHTNESS_SCALE=0.5f` in `platformio.ini` for testing. It's
  not set now; the user controls brightness at run time.
- Don't define macros named `DATA_PIN`, `CLOCK_PIN` or `COLOR_ORDER`: they
  clash with FastLED's template parameters. Use `LED_DATA_PIN` and
  `LED_COLOR_ORDER`.
- Python tools in `tools/`. Effects exist in both `tools/xmastree/effects.py`
  and `firmware/src/effects.cpp`, in the same order, and must stay in step.
- Tests: `cd tools && python -m pytest -q`. They also build the firmware's
  effects, frame parser and serial commands with g++ and compare them with
  the Python.
- `coords/tree.csv` is the user's mapped tree; the firmware headers
  `firmware/include/tree_coords*.h` are generated from it by
  `tools/gen_header.py`.
