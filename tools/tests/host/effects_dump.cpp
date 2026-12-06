// PC build of the firmware effects, used by test_firmware_parity.py.
//   effects_dump names
//   effects_dump <effect index> <t> [<t> ...]
// Stateful effects are stepped at 1/30 s from 0 up to each t.
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <random>

#include "effects.h"
#include "tree_coords_data.h"

float frand(float a, float b) {
  static std::mt19937 rng(7);
  return a + (b - a) * std::uniform_real_distribution<float>(0.f, 1.f)(rng);
}

static TreeGeom geom;
static Col out[MAX_LEDS];

int main(int argc, char** argv) {
  geomInit(geom, TREE_NUM_LEDS, TREE_X, TREE_Y, TREE_Z);
  if (argc == 2 && strcmp(argv[1], "names") == 0) {
    for (int i = 0; i < effectCount(); i++) printf("%s|%d\n", effectAt(i)->name(), effectAt(i)->inCycle() ? 1 : 0);
    return 0;
  }
  if (argc < 3) return 2;
  Effect* e = effectAt(atoi(argv[1]));
  if (!e) return 3;
  e->reset(geom);
  const float dt = 1.f / 30.f;
  float t = 0.f;
  for (int a = 2; a < argc; a++) {
    float target = (float)atof(argv[a]);
    while (t + dt <= target) {
      e->render(geom, t, dt, out);
      t += dt;
    }
    e->render(geom, target, dt, out);
    printf("t %g\n", target);
    for (int i = 0; i < geom.n; i++) printf("%.5f %.5f %.5f\n", out[i].r, out[i].g, out[i].b);
  }
  return 0;
}
