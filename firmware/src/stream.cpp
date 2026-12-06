#include "stream.h"

#include <Arduino.h>
#include <WiFi.h>

#include "app.h"
#include "config.h"
#include "frame_parser.h"

namespace {

WiFiServer server(STREAM_PORT);
WiFiClient client;
uint8_t rawFrame[NUM_LEDS * 3];
Col frame[NUM_LEDS];
uint32_t lastFrameMs = 0;
bool haveFrame = false;

void onFrame(const uint8_t* rgb, uint32_t count, void*) { streamAcceptFrame(rgb, count); }

FrameParser parser(rawFrame, NUM_LEDS, onFrame, nullptr);

}  // namespace

void streamAcceptFrame(const uint8_t* rgb, uint32_t count) {
  for (uint32_t i = 0; i < NUM_LEDS; i++) {
    if (i < count) {
      frame[i] = {rgb[3 * i] / 255.f, rgb[3 * i + 1] / 255.f, rgb[3 * i + 2] / 255.f};
    } else {
      frame[i] = {0, 0, 0};
    }
  }
  lastFrameMs = millis();
  haveFrame = true;
  stats.streamFrames++;
}

void streamBegin() {
  server.begin();
  server.setNoDelay(true);
}

void streamPoll() {
  // The newest connection wins, so a script that crashed without closing its
  // socket doesn't lock the tree out.
  WiFiClient incoming = server.available();
  if (incoming) {
    if (client) client.stop();
    client = incoming;
    client.setNoDelay(true);
    parser.reset();
  }
  if (!client) return;
  if (!client.connected()) {
    client.stop();
    return;
  }
  uint8_t buf[1460];
  int budget = 8;  // don't starve the render loop
  while (budget-- > 0 && client.available() > 0) {
    int n = client.read(buf, sizeof(buf));
    if (n <= 0) break;
    if (!parser.feed(buf, (size_t)n)) {
      client.stop();  // not a NightDriver stream
      return;
    }
  }
}

bool streamActive() { return haveFrame && (millis() - lastFrameMs) < STREAM_HOLD_MS; }

const Col* streamFrame() { return frame; }
