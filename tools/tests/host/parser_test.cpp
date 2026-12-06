// PC build of the firmware's FrameParser, used by test_firmware_parity.py.
//   parser_test <chunk size> < stream.bin
// Prints one line per frame: "frame <count> <first 3 pixels as bytes>".
#include <cstdio>
#include <cstdlib>
#include <vector>

#include "frame_parser.h"

static uint8_t frameBuf[300 * 3];

static void onFrame(const uint8_t* rgb, uint32_t count, void*) {
  printf("frame %u", count);
  for (uint32_t i = 0; i < 9 && i < count * 3; i++) printf(" %u", rgb[i]);
  printf("\n");
}

int main(int argc, char** argv) {
  size_t chunk = argc > 1 ? (size_t)atoi(argv[1]) : 64;
  std::vector<uint8_t> data;
  int c;
  while ((c = getchar()) != EOF) data.push_back((uint8_t)c);
  FrameParser parser(frameBuf, 300, onFrame, nullptr);
  for (size_t off = 0; off < data.size(); off += chunk) {
    size_t n = data.size() - off < chunk ? data.size() - off : chunk;
    if (!parser.feed(data.data() + off, n)) {
      printf("error\n");
      return 0;
    }
  }
  printf("end\n");
  return 0;
}
