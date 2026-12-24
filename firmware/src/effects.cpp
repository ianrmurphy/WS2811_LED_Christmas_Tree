// See effects.h. Keep in step with tools/xmastree/effects.py.
#include "effects.h"

#include <math.h>

namespace {

constexpr float PI_F = 3.14159265358979f;
constexpr float TAU_F = 6.28318530717959f;

inline float clamp01(float v) { return v < 0.f ? 0.f : (v > 1.f ? 1.f : v); }

inline float smoothstep(float e0, float e1, float x) {
  float t = clamp01((x - e0) / (e1 - e0));
  return t * t * (3.f - 2.f * t);
}

inline float wrapAngle(float a) { return a - TAU_F * floorf((a + PI_F) / TAU_F); }

inline Col mix(Col a, Col b, float m) {
  return {a.r + (b.r - a.r) * m, a.g + (b.g - a.g) * m, a.b + (b.b - a.b) * m};
}

inline void addScaled(Col& o, Col c, float s) {
  o.r += c.r * s;
  o.g += c.g * s;
  o.b += c.b * s;
}

inline Col clip(Col c) { return {clamp01(c.r), clamp01(c.g), clamp01(c.b)}; }

// Standard ("spectrum") HSV, hue in turns. Matches hsv() in effects.py.
Col hsv(float h, float s = 1.f, float v = 1.f) {
  h -= floorf(h);
  float hh = h * 6.f;
  int i = (int)floorf(hh);
  float f = hh - i;
  float p = v * (1 - s), q = v * (1 - s * f), t = v * (1 - s * (1 - f));
  switch (i % 6) {
    case 0: return {v, t, p};
    case 1: return {q, v, p};
    case 2: return {p, v, t};
    case 3: return {p, q, v};
    case 4: return {t, p, v};
    default: return {v, p, q};
  }
}

inline float dist(const TreeGeom& g, int i, float px, float py, float pz) {
  float dx = g.x[i] - px, dy = g.y[i] - py, dz = g.z[i] - pz;
  return sqrtf(dx * dx + dy * dy + dz * dz);
}

// ---- 3D value noise; identical integer hash to tools/xmastree/noise.py
inline float hash3(int32_t ix, int32_t iy, int32_t iz) {
  uint32_t h = (uint32_t)ix * 374761393u + (uint32_t)iy * 668265263u + (uint32_t)iz * 1274126177u;
  h = (h ^ (h >> 13)) * 1103515245u;
  h ^= h >> 16;
  return (float)(h & 0xFFFFu) / 65535.f;
}

inline float fade(float f) { return f * f * (3.f - 2.f * f); }
inline float lerp(float a, float b, float t) { return a + (b - a) * t; }

float valueNoise(float x, float y, float z) {
  float x0 = floorf(x), y0 = floorf(y), z0 = floorf(z);
  float fx = fade(x - x0), fy = fade(y - y0), fz = fade(z - z0);
  int32_t ix = (int32_t)x0, iy = (int32_t)y0, iz = (int32_t)z0;
  float x00 = lerp(hash3(ix, iy, iz), hash3(ix + 1, iy, iz), fx);
  float x10 = lerp(hash3(ix, iy + 1, iz), hash3(ix + 1, iy + 1, iz), fx);
  float x01 = lerp(hash3(ix, iy, iz + 1), hash3(ix + 1, iy, iz + 1), fx);
  float x11 = lerp(hash3(ix, iy + 1, iz + 1), hash3(ix + 1, iy + 1, iz + 1), fx);
  return lerp(lerp(x00, x10, fy), lerp(x01, x11, fy), fz);
}

float fbm(float x, float y, float z) {
  return 0.65f * valueNoise(x, y, z) + 0.35f * valueNoise(2 * x + 17.3f, 2 * y + 17.3f, 2 * z + 17.3f);
}

// =========================================================== effects

class WarmWhite : public Effect {
  float phase_[MAX_LEDS], speed_[MAX_LEDS];

 public:
  const char* name() const override { return "Warm White"; }
  void reset(const TreeGeom& g) override {
    for (int i = 0; i < g.n; i++) {
      phase_[i] = frand(0, TAU_F);
      speed_[i] = frand(0.4f, 1.3f);
    }
  }
  void render(const TreeGeom& g, float t, float, Col* out) override {
    for (int i = 0; i < g.n; i++) {
      float s = 0.5f + 0.5f * sinf(t * speed_[i] + phase_[i]);
      float b = 0.45f + 0.55f * s * s * s;
      out[i] = {1.0f * b, 0.55f * b, 0.16f * b};
    }
  }
};

class RotatingPlane : public Effect {
 public:
  const char* name() const override { return "Rotating Plane"; }
  void render(const TreeGeom& g, float t, float, Col* out) override {
    float a = 0.9f * t, tilt = 0.45f * sinf(0.37f * t);
    float nx = cosf(a) * cosf(tilt), ny = sinf(a) * cosf(tilt), nz = sinf(tilt);
    float hue = 0.04f * t;
    Col c1 = hsv(hue), c2 = hsv(hue + 0.5f);
    for (int i = 0; i < g.n; i++) {
      float d = nx * g.x[i] + ny * g.y[i] + nz * (g.z[i] - 0.5f * g.zmax);
      out[i] = mix(c2, c1, smoothstep(-0.12f, 0.12f, d));
    }
  }
};

class CandyCane : public Effect {
 public:
  const char* name() const override { return "Candy Cane"; }
  void render(const TreeGeom& g, float t, float, Col* out) override {
    for (int i = 0; i < g.n; i++) {
      float m = smoothstep(-0.25f, 0.25f, sinf(3 * g.th[i] + 16 * g.h[i] - 2.4f * t));
      out[i] = mix({0.85f, 0.85f, 0.85f}, {1.f, 0.f, 0.f}, m);
    }
  }
};

class RisingRainbow : public Effect {
 public:
  const char* name() const override { return "Rising Rainbow"; }
  void render(const TreeGeom& g, float t, float, Col* out) override {
    for (int i = 0; i < g.n; i++) out[i] = hsv(0.9f * g.h[i] - 0.12f * t + 0.05f * sinf(g.th[i] + t));
  }
};

class Fireworks : public Effect {
  struct Rocket {
    bool used;
    float x, y, t0, zb, hue, tb;  // tb < 0 until it bursts
  };
  static constexpr int MAX_ROCKETS = 8;
  Rocket rockets_[MAX_ROCKETS];
  float nextSpawn_ = 0;

 public:
  const char* name() const override { return "Fireworks"; }
  void reset(const TreeGeom&) override {
    for (auto& r : rockets_) r.used = false;
    nextSpawn_ = 0;
  }
  void render(const TreeGeom& g, float t, float, Col* out) override {
    for (int i = 0; i < g.n; i++) out[i] = {0.02f, 0.02f, 0.06f};
    if (t >= nextSpawn_) {
      for (auto& r : rockets_) {
        if (r.used) continue;
        float ang = frand(0, TAU_F), rad = frand(0, 0.3f);
        r = {true, rad * cosf(ang), rad * sinf(ang), t, frand(0.45f, 0.9f) * g.zmax, frand(0, 1), -1.f};
        break;
      }
      nextSpawn_ = t + frand(0.6f, 1.6f);
    }
    for (auto& r : rockets_) {
      if (!r.used) continue;
      float zr = (t - r.t0) * 0.9f * g.zmax;
      if (r.tb < 0 && zr >= r.zb) r.tb = t;
      if (r.tb < 0) {  // still climbing
        for (int i = 0; i < g.n; i++) {
          float d = dist(g, i, r.x, r.y, zr);
          if (d < 0.6f) addScaled(out[i], {1.f, 0.8f, 0.5f}, expf(-(d / 0.16f) * (d / 0.16f)));
        }
        continue;
      }
      float age = t - r.tb;
      if (age > 2.5f) {
        r.used = false;
        continue;
      }
      float radius = 0.85f * (1 - expf(-3.2f * age));
      float fadeOut = 1.4f * expf(-1.3f * age);
      Col c = hsv(r.hue);
      for (int i = 0; i < g.n; i++) {
        float e = (dist(g, i, r.x, r.y, r.zb) - radius) / 0.15f;
        if (e > -5 && e < 5) addScaled(out[i], c, fadeOut * expf(-e * e));
      }
    }
    for (int i = 0; i < g.n; i++) out[i] = clip(out[i]);
  }
};

class Snowfall : public Effect {
  struct Flake {
    float x, y, z, vz, ph;
  };
  static constexpr int FLAKES = 18;
  Flake flakes_[FLAKES];
  float level_ = 0;
  bool melting_ = false;

  Flake newFlake(const TreeGeom& g, float z) {
    float ang = frand(0, TAU_F);
    float zc = z < g.zmax ? z : g.zmax;
    float span = 1 - zc / g.zmax;
    float rad = sqrtf(frand(0, 1)) * 0.9f * (span > 0.1f ? span : 0.1f);
    return {rad * cosf(ang), rad * sinf(ang), z, frand(0.18f, 0.35f) * g.zmax, frand(0, TAU_F)};
  }

 public:
  const char* name() const override { return "Snowfall"; }
  void reset(const TreeGeom& g) override {
    for (auto& f : flakes_) f = newFlake(g, frand(0, 1.1f) * g.zmax);
    level_ = 0;
    melting_ = false;
  }
  void render(const TreeGeom& g, float t, float dt, Col* out) override {
    for (int i = 0; i < g.n; i++) out[i] = {0.f, 0.f, 0.09f};
    for (auto& f : flakes_) {
      f.z -= f.vz * dt;
      if (f.z < level_) {
        if (!melting_) {
          level_ = fminf(level_ + 0.006f * g.zmax, 0.22f * g.zmax);
          melting_ = level_ >= 0.22f * g.zmax;
        }
        f = newFlake(g, 1.05f * g.zmax);
      }
      float px = f.x + 0.06f * sinf(1.3f * t + f.ph);
      for (int i = 0; i < g.n; i++) {
        float d = dist(g, i, px, f.y, f.z);
        if (d < 0.65f) addScaled(out[i], {0.9f, 0.95f, 1.f}, expf(-(d / 0.13f) * (d / 0.13f)));
      }
    }
    if (melting_) {
      level_ = fmaxf(0.f, level_ - 0.03f * g.zmax * dt);
      melting_ = level_ > 0.f;
    }
    if (level_ > 0.f) {
      for (int i = 0; i < g.n; i++) {
        float gr = 0.55f * smoothstep(level_ + 0.04f * g.zmax, level_ - 0.02f * g.zmax, g.z[i]);
        addScaled(out[i], {0.8f, 0.85f, 1.f}, gr);
      }
    }
    for (int i = 0; i < g.n; i++) out[i] = clip(out[i]);
  }
};

class Fire : public Effect {
 public:
  const char* name() const override { return "Fire"; }
  void render(const TreeGeom& g, float t, float, Col* out) override {
    for (int i = 0; i < g.n; i++) {
      float n = fbm(1.6f * g.x[i], 1.6f * g.y[i], 1.6f * g.z[i] - 1.7f * t);
      float heat = clamp01(1.35f * n - 0.7f * g.h[i] + 0.2f);
      out[i] = {clamp01(3 * heat), clamp01(3 * heat - 1.1f) * 0.85f, clamp01(3 * heat - 2.3f) * 0.6f};
    }
  }
};

class Lighthouse : public Effect {
 public:
  const char* name() const override { return "Lighthouse"; }
  void render(const TreeGeom& g, float t, float, Col* out) override {
    float starPulse = 0.75f + 0.25f * sinf(6 * t);
    for (int i = 0; i < g.n; i++) {
      float a = wrapAngle(g.th[i] - 1.3f * t) / 0.45f;
      Col c = {0.f, 0.12f, 0.03f};
      addScaled(c, {1.f, 0.85f, 0.6f}, expf(-a * a));
      addScaled(c, {1.f, 0.65f, 0.1f}, smoothstep(0.88f, 0.97f, g.h[i]) * starPulse);
      out[i] = clip(c);
    }
  }
};

class GiftRibbon : public Effect {
 public:
  const char* name() const override { return "Gift Ribbon"; }
  void render(const TreeGeom& g, float t, float, Col* out) override {
    float a = 0.45f * t, w = 0.16f, s = sinf(a), c = cosf(a);
    for (int i = 0; i < g.n; i++) {
      float d1 = fabsf(-g.x[i] * s + g.y[i] * c);
      float d2 = fabsf(g.x[i] * c + g.y[i] * s);
      float rib = fmaxf(smoothstep(w, 0.5f * w, d1), smoothstep(w, 0.5f * w, d2));
      out[i] = mix({0.7f, 0.f, 0.02f}, {1.f, 0.62f, 0.08f}, rib);
    }
  }
};

class Shockwave : public Effect {
  static constexpr float PERIOD = 1.2f, LIFE = 3.5f;

 public:
  const char* name() const override { return "Shockwave"; }
  void render(const TreeGeom& g, float t, float, Col* out) override {
    for (int i = 0; i < g.n; i++) out[i] = {0, 0, 0};
    float cz = 0.35f * g.zmax;
    for (int k = (int)floorf((t - LIFE) / PERIOD); k <= (int)floorf(t / PERIOD); k++) {
      float age = t - k * PERIOD;
      if (age < 0 || age >= LIFE) continue;
      Col c = hsv(0.13f * k);
      float fadeOut = expf(-0.6f * age), radius = 0.9f * age;
      for (int i = 0; i < g.n; i++) {
        float e = (dist(g, i, 0, 0, cz) - radius) / 0.18f;
        if (e > -5 && e < 5) addScaled(out[i], c, expf(-e * e) * fadeOut);
      }
    }
    for (int i = 0; i < g.n; i++) out[i] = clip(out[i]);
  }
};

class Twinkle : public Effect {
  float age_[MAX_LEDS];
  uint8_t col_[MAX_LEDS];
  static constexpr int NPAL = 4;
  const Col pal_[NPAL] = {{1.f, 0.75f, 0.3f}, {1.f, 1.f, 1.f}, {1.f, 0.1f, 0.05f}, {0.2f, 0.35f, 1.f}};

 public:
  const char* name() const override { return "Twinkle"; }
  void reset(const TreeGeom& g) override {
    for (int i = 0; i < g.n; i++) {
      age_[i] = 99.f;
      col_[i] = (uint8_t)frand(0, NPAL);
    }
  }
  void render(const TreeGeom& g, float, float dt, Col* out) override {
    for (int i = 0; i < g.n; i++) {
      if (frand(0, 1) < 0.6f * dt) {
        age_[i] = 0;
        col_[i] = (uint8_t)frand(0, NPAL);
      }
      Col c = {0.f, 0.09f, 0.f};
      addScaled(c, pal_[col_[i] % NPAL], expf(-3.f * age_[i]));
      out[i] = clip(c);
      age_[i] += dt;
    }
  }
};

class Scanner : public Effect {
 public:
  const char* name() const override { return "Scanner"; }
  void render(const TreeGeom& g, float t, float, Col* out) override {
    float zs = g.zmax * (0.5f + 0.55f * sinf(0.8f * t));
    for (int i = 0; i < g.n; i++) {
      float e = (g.z[i] - zs) / (0.07f * g.zmax);
      Col c = {0.05f, 0.f, 0.08f};
      addScaled(c, hsv(0.08f * t + 0.3f * g.h[i]), expf(-e * e));
      out[i] = clip(c);
    }
  }
};

// Wiring check by strip index. Not in the playlist.
class BringUp : public Effect {
 public:
  const char* name() const override { return "Bring-up Test"; }
  bool inCycle() const override { return false; }
  void render(const TreeGeom& g, float t, float, Col* out) override {
    for (int i = 0; i < g.n; i++) {
      float v = (i % 50 == 0) ? 0.8f : (i % 10 == 0 ? 0.25f : 0.f);
      out[i] = {v, v, v};
    }
    if (g.n > 0) out[(int)(t * 30) % g.n] = {1, 1, 1};
    if (g.n > 2) {
      out[0] = {1, 0, 0};
      out[1] = {0, 1, 0};
      out[2] = {0, 0, 1};
    }
  }
};

// Mapping check: each quarter of the tree, seen from above, in turn for 2 s,
// then all four. Front (towards the camera in view 0, -y) red, right (+x)
// green, back (+y) blue, left (-x) yellow. Not in the playlist.
class QuadrantTest : public Effect {
 public:
  const char* name() const override { return "Quadrant Test"; }
  bool inCycle() const override { return false; }
  void render(const TreeGeom& g, float t, float, Col* out) override {
    static const Col kColours[4] = {{1, 0, 0}, {0, 1, 0}, {0, 0, 1}, {1, 0.7f, 0}};
    const float pi = 3.14159265f;
    int phase = ((int)floorf(t / 2.f)) % 5;
    for (int i = 0; i < g.n; i++) {
      int q = ((int)floorf((g.th[i] + 0.75f * pi) / (0.5f * pi)) % 4 + 4) % 4;
      out[i] = (phase == 4 || q == phase) ? kColours[q] : Col{0, 0, 0};
    }
  }
};

// Eight vertical stripes in two opposite colours, turning round the trunk.
class VerticalStripes : public Effect {
 public:
  const char* name() const override { return "Vertical Stripes"; }
  void render(const TreeGeom& g, float t, float, Col* out) override {
    float hue = 0.03f * t;
    Col c1 = hsv(hue), c2 = hsv(hue + 0.5f);
    for (int i = 0; i < g.n; i++) {
      float m = smoothstep(-0.25f, 0.25f, sinf(4 * (g.th[i] - 0.8f * t)));
      out[i] = mix(c2, c1, m);
    }
  }
};

// The tree cut into n slices seen from above, lit one at a time going round
// from the front (as in Quadrant Test), then all spinning round once.
class Sectors : public Effect {
  int n_;
  const char* name_;

 public:
  Sectors(int n, const char* name) : n_(n), name_(name) {}
  const char* name() const override { return name_; }
  void render(const TreeGeom& g, float t, float, Col* out) override {
    const float step = 0.6f, spin = 6.f;
    float rnd = n_ * step;
    float tc = fmodf(t, rnd + spin);
    if (tc < 0) tc += rnd + spin;
    bool spinning = tc >= rnd;
    float ts = tc - rnd;
    float shift = spinning ? ts / spin : 0.f;
    int k = (int)floorf(tc / step);
    float fadeIn = spinning ? smoothstep(0.f, 0.8f, ts) : 0.f;
    float tail = spinning ? smoothstep(spin - 0.6f, spin, ts) : 0.f;
    for (int i = 0; i < g.n; i++) {
      float s = ((g.th[i] + 0.5f * PI_F) / TAU_F - shift) * n_ + 0.5f;  // slice 0 centred on the front
      float fl = floorf(s);
      int q = (((int)fl) % n_ + n_) % n_;
      float frac = s - fl;
      float edge = smoothstep(0.f, 0.08f, frac) * smoothstep(1.f, 0.92f, frac);  // gap between slices
      float b;
      if (!spinning) {
        float age = tc - q * step;
        b = q <= k ? expf(-fmaxf(0.f, age - step) / 0.6f) : 0.f;
      } else {
        float end = expf(-fmaxf(0.f, rnd - q * step - step) / 0.6f);  // where the round left off
        b = end + (1.f - end) * fadeIn;
        if (q != 0) b *= 1.f - tail;
      }
      Col c = hsv((float)q / n_);
      float v = b * edge;
      out[i] = {c.r * v, c.g * v, c.b * v};
    }
  }
};

// A sheet of light passes left to right (red), front to back (green), then
// bottom to top (blue).
class PlaneSweep : public Effect {
 public:
  const char* name() const override { return "Plane Sweep"; }
  void render(const TreeGeom& g, float t, float, Col* out) override {
    static const Col kColours[3] = {{1.f, 0.15f, 0.1f}, {0.1f, 1.f, 0.25f}, {0.2f, 0.35f, 1.f}};
    const float sweep = 3.f;
    float tc = fmodf(t, 3 * sweep);
    if (tc < 0) tc += 3 * sweep;
    int axis = (int)floorf(tc / sweep);
    if (axis > 2) axis = 2;
    float f = (tc - axis * sweep) / sweep;
    float p = axis < 2 ? -1.3f + 2.6f * f : g.zmax * (-0.15f + 1.3f * f);
    float w = axis < 2 ? 0.18f : 0.07f * g.zmax;
    const float* coord = axis == 0 ? g.x : (axis == 1 ? g.y : g.z);
    for (int i = 0; i < g.n; i++) {
      float e = (coord[i] - p) / w;
      float v = 0.05f + expf(-e * e);
      Col c = kColours[axis];
      out[i] = clip({c.r * v, c.g * v, c.b * v});
    }
  }
};

// Red and green checkerboard, eight squares round by five up, turning and rising.
class Checkerboard : public Effect {
 public:
  const char* name() const override { return "Checkerboard"; }
  void render(const TreeGeom& g, float t, float, Col* out) override {
    for (int i = 0; i < g.n; i++) {
      float v = sinf(4 * (g.th[i] - 0.5f * t)) * sinf(5 * PI_F * (g.h[i] - 0.08f * t));
      out[i] = mix({0.85f, 0.02f, 0.02f}, {0.05f, 0.6f, 0.1f}, smoothstep(-0.15f, 0.15f, v));
    }
  }
};

// Three glowing balls circle the tree at different heights, speeds and directions.
class Orbits : public Effect {
 public:
  const char* name() const override { return "Orbits"; }
  void render(const TreeGeom& g, float t, float, Col* out) override {
    static const float kSpeeds[3] = {1.1f, -0.8f, 0.6f};
    float bx[3], by[3], bz[3];
    Col bc[3];
    for (int k = 0; k < 3; k++) {
      float hk = 0.5f + 0.4f * sinf(0.31f * t + 2.1f * k);
      float rad = 0.8f * (1 - 0.75f * hk);
      float ph = kSpeeds[k] * t + k * TAU_F / 3;
      bx[k] = rad * cosf(ph);
      by[k] = rad * sinf(ph);
      bz[k] = hk * g.zmax;
      bc[k] = hsv(k / 3.f + 0.05f * t);
    }
    for (int i = 0; i < g.n; i++) {
      Col c = {0.02f, 0.02f, 0.02f};
      for (int k = 0; k < 3; k++) {
        float d = dist(g, i, bx[k], by[k], bz[k]) / 0.45f;
        addScaled(c, bc[k], expf(-d * d));
      }
      out[i] = clip(c);
    }
  }
};

WarmWhite warmWhite;
RotatingPlane rotatingPlane;
CandyCane candyCane;
RisingRainbow risingRainbow;
Fireworks fireworks;
Snowfall snowfall;
Fire fire;
Lighthouse lighthouse;
GiftRibbon giftRibbon;
Shockwave shockwave;
Twinkle twinkle;
Scanner scanner;
BringUp bringUp;
QuadrantTest quadrantTest;
VerticalStripes verticalStripes;
Sectors sixSectors(6, "Six Sectors");
Sectors eightSectors(8, "Eight Sectors");
PlaneSweep planeSweep;
Checkerboard checkerboard;
Orbits orbits;

// Same order as EFFECTS in effects.py; the web UI and API use these indices.
Effect* const kEffects[] = {&warmWhite, &rotatingPlane, &candyCane, &risingRainbow, &fireworks,
                            &snowfall,  &fire,          &lighthouse, &giftRibbon,   &shockwave,
                            &twinkle,   &scanner,       &bringUp,   &quadrantTest, &verticalStripes,
                            &sixSectors, &eightSectors, &planeSweep, &checkerboard, &orbits};

}  // namespace

void geomInit(TreeGeom& g, int n, const float* x, const float* y, const float* z) {
  g.n = n > MAX_LEDS ? MAX_LEDS : n;
  float zmax = 0.f;
  for (int i = 0; i < g.n; i++) zmax = fmaxf(zmax, z[i]);
  g.zmax = zmax > 0 ? zmax : 1.f;
  for (int i = 0; i < g.n; i++) {
    g.x[i] = x[i];
    g.y[i] = y[i];
    g.z[i] = z[i];
    g.r[i] = sqrtf(x[i] * x[i] + y[i] * y[i]);
    g.th[i] = atan2f(y[i], x[i]);
    g.h[i] = clamp01(z[i] / g.zmax);
  }
}

int effectCount() { return (int)(sizeof(kEffects) / sizeof(kEffects[0])); }
static_assert(sizeof(kEffects) / sizeof(kEffects[0]) <= 32, "the playlist is a 32-bit mask");

uint32_t defaultPlaylist() {
  uint32_t mask = 0;
  for (int i = 0; i < effectCount(); i++) {
    if (kEffects[i]->inCycle()) mask |= 1u << i;
  }
  return mask;
}

Effect* effectAt(int index) {
  if (index < 0 || index >= effectCount()) return nullptr;
  return kEffects[index];
}
