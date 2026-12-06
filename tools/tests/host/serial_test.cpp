// PC build of the firmware's USB serial handling (serial_cmd.cpp), used by
// test_firmware_parity.py.
//   serial_test <chunk size> [<ms between chunks>] < input.bin
// Feeds the input to serialPoll() a chunk at a time and prints what the board
// would print, plus "[frame <count> <first pixel>]" for each frame shown and
// "[effect N]" etc. for each app call.
#include <Arduino.h>

#include "app.h"
#include "effects.h"
#include "serial_cmd.h"
#include "stream.h"

uint32_t fakeMillis = 0;
FakeSerial Serial;
AppSettings settings = {true, 0, 128, true, 60};
AppStats stats = {};

float frand(float a, float b) { return a + (b - a) * 0.5f; }

void appSelectEffect(int i) { settings.effect = i; printf("[effect %d]\n", i); }
void appSetPower(bool on) { settings.power = on; printf("[power %d]\n", on); }
void appNextEffect() { settings.effect = (settings.effect + 1) % effectCount(); printf("[next]\n"); }
void appPrintNetworkStatus() { printf("[wifi]\n"); }
void appSettingsChanged() {}

void streamAcceptFrame(const uint8_t* rgb, uint32_t count) {
  printf("[frame %u %u %u %u]\n", count, rgb[0], rgb[1], rgb[2]);
}

int main(int argc, char** argv) {
  size_t chunk = argc > 1 ? (size_t)atoi(argv[1]) : 64;
  uint32_t gap = argc > 2 ? (uint32_t)atoi(argv[2]) : 1;
  int c;
  while ((c = getchar()) != EOF) Serial.in.push_back((uint8_t)c);
  std::vector<uint8_t> all = Serial.in;
  Serial.in.clear();
  for (size_t off = 0; off < all.size(); off += chunk) {
    size_t n = all.size() - off < chunk ? all.size() - off : chunk;
    Serial.in.insert(Serial.in.end(), all.begin() + off, all.begin() + off + n);
    fakeMillis += gap;
    serialPoll();
  }
  printf("\n[end]\n");
  return 0;
}
