// State shared between the main loop, the web UI and the stream server.
#pragma once
#include <stdint.h>

struct AppSettings {
  bool power;
  int effect;
  uint8_t brightness;
  bool cycle;
  uint16_t cycleSeconds;
  uint32_t playlist;  // bit i set: effect i is in the playlist (never 0)
};

struct AppStats {
  float fps;
  uint32_t milliamps;  // estimated LED current for the last frame
  bool streaming;
  uint32_t streamFrames;
};

extern AppSettings settings;
extern AppStats stats;

inline bool appInPlaylist(int e) { return e >= 0 && e < 32 && ((settings.playlist >> e) & 1u); }

void appSelectEffect(int index);  // crossfades to the effect and saves the choice
void appSetPower(bool on);
void appNextEffect();             // next effect in the playlist
void appPrintNetworkStatus();     // WiFi status to the serial port
void appSettingsChanged();        // save to flash shortly (debounced)
