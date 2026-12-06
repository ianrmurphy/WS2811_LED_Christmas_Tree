// Incremental parser for the NightDriver colour-data protocol (TCP 49152).
//
// Plain C++ so it can be unit-tested on a PC. Frame layout, little-endian:
//   uint16 command (3 = PIXELDATA64)  uint16 channel  uint32 pixel count
//   uint64 seconds  uint64 microseconds  then 3 bytes RGB per pixel
// Compressed packets (tag 0x44415645) are recognised and skipped: send
// uncompressed frames (tools/xmastree/nightdriver.py always does).
// Timestamps are ignored; frames are shown as soon as they arrive.
#pragma once
#include <stddef.h>
#include <stdint.h>
#include <string.h>

class FrameParser {
 public:
  static constexpr uint16_t CMD_PIXELDATA64 = 3;
  static constexpr uint32_t COMPRESSED_TAG = 0x44415645;
  static constexpr uint32_t MAX_PIXELS_ON_WIRE = 65535;  // sanity limit

  // Called once per complete frame with min(count, capacity) pixels.
  typedef void (*FrameFn)(const uint8_t* rgb, uint32_t count, void* ctx);

  FrameParser(uint8_t* frameBuf, uint32_t capacityPixels, FrameFn fn, void* ctx)
      : frame_(frameBuf), capacity_(capacityPixels), fn_(fn), ctx_(ctx) {}

  void reset() {
    state_ = HEADER;
    have_ = 0;
    need_ = 4;
  }

  // Returns false if the data is not a valid stream (drop the connection).
  bool feed(const uint8_t* p, size_t len) {
    while (len > 0) {
      if (state_ == HEADER) {
        size_t take = need_ - have_;
        if (take > len) take = len;
        memcpy(hdr_ + have_, p, take);
        have_ += take;
        p += take;
        len -= take;
        if (have_ < need_) return true;  // wait for more bytes
        if (need_ == 4) {
          need_ = (rd32(hdr_) == COMPRESSED_TAG) ? 16 : 24;
          continue;
        }
        if (need_ == 16) {  // compressed: skip its payload
          skip_ = rd32(hdr_ + 4);
          state_ = SKIP;
          if (skip_ == 0) reset();
          continue;
        }
        uint16_t cmd = rd16(hdr_);
        uint32_t count = rd32(hdr_ + 4);
        if (cmd != CMD_PIXELDATA64 || count > MAX_PIXELS_ON_WIRE) return false;
        count_ = count;
        payloadNeed_ = count * 3;
        payloadHave_ = 0;
        state_ = PAYLOAD;
        if (payloadNeed_ == 0) finishFrame();
      } else if (state_ == PAYLOAD) {
        size_t take = payloadNeed_ - payloadHave_;
        if (take > len) take = len;
        uint32_t cap = capacity_ * 3;
        if (payloadHave_ < cap) {
          size_t keep = cap - payloadHave_;
          if (keep > take) keep = take;
          memcpy(frame_ + payloadHave_, p, keep);
        }
        payloadHave_ += take;
        p += take;
        len -= take;
        if (payloadHave_ == payloadNeed_) finishFrame();
      } else {  // SKIP
        size_t take = skip_ < len ? skip_ : len;
        skip_ -= take;
        p += take;
        len -= take;
        if (skip_ == 0) reset();
      }
    }
    return true;
  }

 private:
  enum State { HEADER, PAYLOAD, SKIP };

  static uint16_t rd16(const uint8_t* b) { return (uint16_t)(b[0] | (b[1] << 8)); }
  static uint32_t rd32(const uint8_t* b) {
    return (uint32_t)b[0] | ((uint32_t)b[1] << 8) | ((uint32_t)b[2] << 16) | ((uint32_t)b[3] << 24);
  }

  void finishFrame() {
    if (fn_) fn_(frame_, count_ < capacity_ ? count_ : capacity_, ctx_);
    reset();
  }

  uint8_t* frame_;
  uint32_t capacity_;
  FrameFn fn_;
  void* ctx_;
  State state_ = HEADER;
  uint8_t hdr_[24];
  size_t have_ = 0, need_ = 4;
  uint32_t count_ = 0, payloadNeed_ = 0, payloadHave_ = 0, skip_ = 0;
};
