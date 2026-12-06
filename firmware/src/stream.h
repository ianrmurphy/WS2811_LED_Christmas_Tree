// TCP server for the NightDriver colour-data protocol. While frames keep
// arriving they replace the built-in effects (used for mapping and for
// effects streamed from a PC).
#pragma once
#include "effects.h"

void streamBegin();
void streamPoll();                 // call every loop
bool streamActive();               // a frame arrived within STREAM_HOLD_MS
const Col* streamFrame();          // latest frame, NUM_LEDS colours 0..1
