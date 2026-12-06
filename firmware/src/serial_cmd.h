// Text commands over the USB serial port (115200 baud), for controlling the
// tree without WiFi. Open `pio device monitor` and type `help`.
//
//   status                 settings, current draw, frame rate (Enter alone does the same)
//   list                   effects with their numbers
//   effect <number|name>   e.g. "effect 2" or "effect candy cane"
//   next                   next effect in the playlist
//   brightness <1-255>     e.g. "brightness 80"
//   on / off               fade the LEDs on or off
//   cycle on|off|<secs>    automatic playlist, e.g. "cycle 90"
//   playlist [...]         show or choose the playlist's effects: "playlist 0 2 5-8",
//                          "playlist add fire", "playlist remove 4", "playlist default"
//   wifi                   WiFi status
//   help                   this list
//
// Changes are saved to flash, as with the web page.
//
// The same port also accepts binary NightDriver frames (see frame_parser.h),
// so the mapping and streaming tools work over USB: run them with
// --port COM5 (or /dev/ttyUSB0) instead of --host. A frame starts with the
// byte 0x03, which can't be typed, so frames and typed commands don't mix up.
#pragma once

void serialBegin();
void serialPoll();  // call every loop
