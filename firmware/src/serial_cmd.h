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
//   wifi                   WiFi status
//   help                   this list
//
// Changes are saved to flash, as with the web page.
#pragma once

void serialBegin();
void serialPoll();  // call every loop
