// TCP server for the NightDriver colour-data protocol. While frames keep
// arriving (over WiFi or USB) they replace the built-in effects (used for mapping and for
// effects streamed from a PC).
#pragma once
#include <stdint.h>

#include "effects.h"

void streamBegin();
void streamPoll();                 // call every loop
bool streamActive();               // a frame arrived within STREAM_HOLD_MS
const Col* streamFrame();          // latest frame, NUM_LEDS colours 0..1

// Show a frame that arrived another way (USB serial, see serial_cmd.h).
void streamAcceptFrame(const uint8_t* rgb, uint32_t count);
