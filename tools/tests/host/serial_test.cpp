// PC build of the firmware's USB serial handling (serial_cmd.cpp), used by
// test_firmware_parity.py.
//   serial_test <chunk size> [<ms between chunks>] < input.bin
//   serial_test live        talk to it interactively on stdin/stdout, in real time
// Feeds the input to serialPoll() a chunk at a time and prints what the board
// would print, plus "[frame <count> <first pixel>]" for each frame shown and
// "[effect N]" etc. for each app call.
#include <Arduino.h>
#include <poll.h>
#include <time.h>
#include <unistd.h>

#include "app.h"
#include "effects.h"
#include "serial_cmd.h"
#include "stream.h"

uint32_t fakeMillis = 0;
FakeSerial Serial;
AppSettings settings = {true, 0, 128, true, 60, 0};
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

static int live() {
  setvbuf(stdout, nullptr, _IONBF, 0);
  for (;;) {
    pollfd p = {0, POLLIN, 0};
    if (poll(&p, 1, 5) > 0) {
      uint8_t buf[512];
      ssize_t n = read(0, buf, sizeof(buf));
      if (n <= 0) return 0;
      Serial.in.insert(Serial.in.end(), buf, buf + n);
    }
    timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    fakeMillis = (uint32_t)(ts.tv_sec * 1000 + ts.tv_nsec / 1000000);
    serialPoll();
  }
}

int main(int argc, char** argv) {
  settings.playlist = defaultPlaylist();
  if (argc > 1 && !strcmp(argv[1], "live")) return live();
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
