// Just enough of Arduino.h to build serial_cmd.cpp on a PC (see serial_test.cpp).
#pragma once
#include <cstdarg>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <vector>

extern uint32_t fakeMillis;
inline uint32_t millis() { return fakeMillis; }

struct FakeSerial {
  std::vector<uint8_t> in;
  size_t pos = 0;
  int available() { return (int)(in.size() - pos); }
  int read() { return pos < in.size() ? in[pos++] : -1; }
  void print(const char* s) { fputs(s, stdout); }
  void print(char c) { putchar(c); }
  void println(const char* s = "") { printf("%s\n", s); }
  int printf(const char* fmt, ...) __attribute__((format(printf, 2, 3))) {
    va_list ap;
    va_start(ap, fmt);
    int n = vprintf(fmt, ap);
    va_end(ap);
    return n;
  }
};
extern FakeSerial Serial;
