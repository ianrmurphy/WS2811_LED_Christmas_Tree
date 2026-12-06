// State shared between the main loop, the web UI and the stream server.
#pragma once
#include <stdint.h>

struct AppSettings {
  bool power;
  int effect;
  uint8_t brightness;
  bool cycle;
  uint16_t cycleSeconds;
};

struct AppStats {
  float fps;
  uint32_t milliamps;  // estimated LED current for the last frame
  bool streaming;
  uint32_t streamFrames;
};

extern AppSettings settings;
extern AppStats stats;

void appSelectEffect(int index);  // crossfades to the effect and saves the choice
void appSetPower(bool on);
void appNextEffect();             // next effect in the playlist
void appPrintNetworkStatus();     // WiFi status to the serial port
void appSettingsChanged();        // save to flash shortly (debounced)
