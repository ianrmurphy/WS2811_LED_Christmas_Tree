// Tree effects as functions of each LED's 3D position and time.
//
// Plain C++ (no Arduino or FastLED), so the same file also builds on a PC for
// the parity test in tools/tests/test_firmware_parity.py. The Python versions
// in tools/xmastree/effects.py use the same order, maths and constants.
#pragma once
#include <stddef.h>
#include <stdint.h>

#ifndef MAX_LEDS
#define MAX_LEDS 1024
#endif

struct Col {
  float r, g, b;
};

// LED positions (GIFT convention: trunk on the z axis, base radius ~1, z >= 0
// upwards) plus derived values, computed once at boot.
struct TreeGeom {
  int n = 0;
  float x[MAX_LEDS], y[MAX_LEDS], z[MAX_LEDS];
  float r[MAX_LEDS];   // distance from the trunk
  float th[MAX_LEDS];  // angle around the trunk, -pi..pi
  float h[MAX_LEDS];   // normalised height 0..1
  float zmax = 1.0f;
};

void geomInit(TreeGeom& g, int n, const float* x, const float* y, const float* z);

// Random float in [a, b). Supplied by the platform (main.cpp, or the PC test).
float frand(float a, float b);

class Effect {
 public:
  virtual ~Effect() {}
  virtual const char* name() const = 0;
  virtual bool inCycle() const { return true; }  // in the default playlist?
  virtual void reset(const TreeGeom&) {}         // called when the effect starts
  // t = seconds since the effect started, dt = seconds since the last frame.
  // Write one colour per LED, components 0..1 (values above 1 are clipped).
  virtual void render(const TreeGeom& g, float t, float dt, Col* out) = 0;
};

int effectCount();
uint32_t defaultPlaylist();  // bit i set for each effect whose inCycle() is true
Effect* effectAt(int index);
