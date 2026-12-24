// WS2811 Christmas tree: 3D-mapped effects on an ESP32.
//
// Loop: WiFi + web page + NightDriver stream socket, then ~60 times a second
// render the current effect (or the latest streamed frame), crossfade if the
// effect just changed, apply gamma and a current limit, and show it.
#include <Arduino.h>
#include <ArduinoOTA.h>
#include <ESPmDNS.h>
#include <FastLED.h>
#include <Preferences.h>
#include <WiFi.h>
#include <esp_random.h>
#include <time.h>

#include "app.h"
#include "config.h"
#include "effects.h"
#include "serial_cmd.h"
#include "stream.h"
#include "tree_coords_data.h"
#include "webui.h"

#if __has_include("secrets.h")
#include "secrets.h"
#else
#define WIFI_SSID ""
#define WIFI_PASSWORD ""
#define OTA_PASSWORD ""
#endif

static_assert(NUM_LEDS <= MAX_LEDS, "More LEDs than MAX_LEDS: raise MAX_LEDS in platformio.ini");

AppSettings settings = {true, 0, DEFAULT_BRIGHTNESS, true, DEFAULT_CYCLE_SECONDS};
AppStats stats = {};

float frand(float a, float b) { return a + (b - a) * ((esp_random() >> 8) * (1.0f / 16777216.0f)); }

namespace {

TreeGeom geom;
static_assert(STRIP1_LEDS + STRIP2_LEDS == NUM_LEDS,
              "STRIP1_LEDS + STRIP2_LEDS in config.h must match the coordinates: run tools/gen_header.py");

CRGB leds[NUM_LEDS];
Col bufCur[NUM_LEDS], bufPrev[NUM_LEDS];
uint8_t gammaLut[1024];
Preferences prefs;

Effect* cur = nullptr;
Effect* prev = nullptr;
uint32_t curStartMs = 0, prevStartMs = 0, fadeStartMs = 0, lastCycleMs = 0, lastFrameMs = 0;
bool fading = false;
float master = 0.f;  // power fade level 0..1

bool dirty = false;
uint32_t dirtyMs = 0;

bool netStarted = false, apStarted = false;
uint32_t lastStaOkMs = 0;

// ------------------------------------------------------------ effects
void startEffect(int index, bool crossfade) {
  Effect* e = effectAt(index);
  if (!e) return;
  uint32_t now = millis();
  if (crossfade && cur && cur != e && prev != e) {
    prev = cur;
    prevStartMs = curStartMs;
    fadeStartMs = now;
    fading = true;
  } else {
    fading = false;
  }
  cur = e;
  cur->reset(geom);
  curStartMs = now;
  lastCycleMs = now;
}

void cycleTick(uint32_t now) {
  // An effect chosen from outside the playlist stays on until changed.
  if (!settings.cycle || stats.streaming || !appInPlaylist(settings.effect)) return;
  if (now - lastCycleMs < (uint32_t)settings.cycleSeconds * 1000u) return;
  int n = effectCount(), e = settings.effect;
  for (int k = 0; k < n; k++) {
    e = (e + 1) % n;
    if (appInPlaylist(e)) break;
  }
  settings.effect = e;
  startEffect(e, true);  // the playlist position isn't worth a flash write
}

// ------------------------------------------------------------ output
inline uint8_t gam(float v) {
  if (v <= 0.f) return 0;
  if (v >= 1.f) return gammaLut[1023];
  return gammaLut[(int)(v * 1023.f + 0.5f)];
}

void output(const Col* buf, float level) {
  uint32_t sum = 0;
  for (int i = 0; i < NUM_LEDS; i++) {
    leds[i] = CRGB(gam(buf[i].r), gam(buf[i].g), gam(buf[i].b));
    sum += leds[i].r + leds[i].g + leds[i].b;
  }
  // Current limit: estimate the draw from the frame's PWM levels.
  float bright = settings.brightness * level * BRIGHTNESS_SCALE;
  const float idle = (float)NUM_LEDS * IDLE_MA_PER_PIXEL;
  float active = sum / 255.f * MA_PER_CHANNEL * (bright / 255.f);
  float budget = MAX_MILLIAMPS - idle;
  if (active > budget && active > 0.f) {
    bright *= budget / active;
    active = budget;
  }
  stats.milliamps = (uint32_t)(active + idle);
  FastLED.setBrightness((uint8_t)constrain(bright, 0.f, 255.f));
  FastLED.show();
}

void renderFrame(uint32_t now, float dt) {
  if (streamActive()) {
    stats.streaming = true;
    output(streamFrame(), 1.f);
    return;
  }
  stats.streaming = false;

  cur->render(geom, (now - curStartMs) / 1000.f, dt, bufCur);
  if (fading) {
    float m = (now - fadeStartMs) / (float)CROSSFADE_MS;
    if (m >= 1.f) {
      fading = false;
      prev = nullptr;
    } else {
      prev->render(geom, (now - prevStartMs) / 1000.f, dt, bufPrev);
      for (int i = 0; i < NUM_LEDS; i++) {
        bufCur[i].r = bufPrev[i].r + (bufCur[i].r - bufPrev[i].r) * m;
        bufCur[i].g = bufPrev[i].g + (bufCur[i].g - bufPrev[i].g) * m;
        bufCur[i].b = bufPrev[i].b + (bufCur[i].b - bufPrev[i].b) * m;
      }
    }
  }
  float target = settings.power ? 1.f : 0.f;
  float step = dt * 1000.f / POWER_FADE_MS;
  master = master < target ? fminf(target, master + step) : fmaxf(target, master - step);
  output(bufCur, master * master);  // squared so the fade looks even to the eye
}

// ------------------------------------------------------------ settings
void loadSettings() {
  prefs.begin("xmastree", false);
  settings.power = prefs.getBool("power", true);
  settings.effect = prefs.getInt("effect", 0);
  if (settings.effect < 0 || settings.effect >= effectCount()) settings.effect = 0;
  settings.brightness = prefs.getUChar("bright", DEFAULT_BRIGHTNESS);
  settings.cycle = prefs.getBool("cycle", true);
  settings.cycleSeconds = prefs.getUShort("cycsec", DEFAULT_CYCLE_SECONDS);
  // Only a playlist that differs from the default is stored, so new effects
  // added to the default in later firmware show up without a reset.
  uint32_t valid = effectCount() >= 32 ? 0xFFFFFFFFu : (1u << effectCount()) - 1u;
  settings.playlist = prefs.isKey("plist") ? (uint32_t)prefs.getULong("plist", 0) & valid : 0;
  if (!settings.playlist) settings.playlist = defaultPlaylist();
}

void saveTick() {
  if (!dirty || millis() - dirtyMs < 2000) return;  // wait for slider drags to finish
  prefs.putBool("power", settings.power);
  prefs.putInt("effect", settings.effect);
  prefs.putUChar("bright", settings.brightness);
  prefs.putBool("cycle", settings.cycle);
  prefs.putUShort("cycsec", settings.cycleSeconds);
  if (settings.playlist != defaultPlaylist()) {
    prefs.putULong("plist", settings.playlist);
  } else if (prefs.isKey("plist")) {
    prefs.remove("plist");
  }
  dirty = false;
}

// ------------------------------------------------------------ network
const char* staStatusText() {
  switch (WiFi.status()) {
    case WL_CONNECTED: return "connected";
    case WL_NO_SSID_AVAIL: return "network not found (the ESP32 needs 2.4 GHz WiFi; check the name)";
    case WL_CONNECT_FAILED: return "connection refused (check the password)";
    case WL_CONNECTION_LOST: return "connection lost";
    case WL_IDLE_STATUS: return "trying to connect";
    default: return "not connected";
  }
}

// Printed at boot, on every change, and whenever you press Enter in the serial monitor.
void printWifiStatus() {
  if (!strlen(WIFI_SSID)) {
    Serial.println("WiFi: no network set (create firmware/include/secrets.h)");
  } else if (WiFi.status() == WL_CONNECTED) {
    Serial.printf("WiFi: connected to \"%s\", signal %d dBm\n", WIFI_SSID, (int)WiFi.RSSI());
    Serial.printf("      open http://%s.local/ or http://%s/\n", HOSTNAME, WiFi.localIP().toString().c_str());
  } else {
    Serial.printf("WiFi: \"%s\": %s\n", WIFI_SSID, staStatusText());
  }
  if (apStarted) {
    Serial.printf("      own network \"%s\" (password \"%s\") is on: join it and open http://%s/\n", AP_SSID,
                  AP_PASSWORD, WiFi.softAPIP().toString().c_str());
  }
}

void startAp() {
  WiFi.mode(strlen(WIFI_SSID) ? WIFI_AP_STA : WIFI_AP);
  WiFi.softAP(AP_SSID, AP_PASSWORD);
  apStarted = true;
  printWifiStatus();
}

void stopAp() {
  WiFi.softAPdisconnect(true);
  WiFi.mode(WIFI_STA);
  apStarted = false;
}

void startServices() {
  webBegin();
  streamBegin();
  ArduinoOTA.setHostname(HOSTNAME);
  if (strlen(OTA_PASSWORD)) ArduinoOTA.setPassword(OTA_PASSWORD);
  ArduinoOTA.onStart([] {
    FastLED.setBrightness(0);
    FastLED.show();
  });
  ArduinoOTA.begin();  // also starts mDNS as HOSTNAME.local
  MDNS.addService("http", "tcp", 80);
  configTzTime(TIMEZONE, "pool.ntp.org", "time.google.com");
  netStarted = true;
}

void wifiTick() {
  uint32_t now = millis();
  bool haveSsid = strlen(WIFI_SSID) > 0;
  bool sta = haveSsid && WiFi.status() == WL_CONNECTED;
  if (sta) lastStaOkMs = now;
  static bool wasSta = false;
  if (sta != wasSta) {
    wasSta = sta;
    printWifiStatus();
  }
  if (!apStarted && !sta && (!haveSsid || now - lastStaOkMs > WIFI_CONNECT_TIMEOUT_MS)) startAp();
  if (apStarted && sta) stopAp();
  if (!netStarted && (sta || apStarted)) startServices();
  if (netStarted) {
    ArduinoOTA.handle();
    webPoll();
    streamPoll();
  }
}

// ------------------------------------------------------------ schedule
void scheduleTick() {
#if SCHEDULE_ENABLED
  static uint32_t lastCheck = 0;
  static int lastInWindow = -1;
  if (millis() - lastCheck < 1000) return;
  lastCheck = millis();
  struct tm now;
  if (!getLocalTime(&now, 0)) return;  // clock not set yet
  int m = now.tm_hour * 60 + now.tm_min;
  bool in = SCHEDULE_ON_MINUTES < SCHEDULE_OFF_MINUTES
                ? (m >= SCHEDULE_ON_MINUTES && m < SCHEDULE_OFF_MINUTES)
                : (m >= SCHEDULE_ON_MINUTES || m < SCHEDULE_OFF_MINUTES);
  if ((int)in != lastInWindow) {  // act only at the on/off times
    lastInWindow = in;
    appSetPower(in);
    appSettingsChanged();
  }
#endif
}

}  // namespace

// ------------------------------------------------------------ app.h
void appSelectEffect(int index) {
  if (index < 0 || index >= effectCount()) return;
  settings.effect = index;
  startEffect(index, true);
  appSettingsChanged();
}

void appSetPower(bool on) { settings.power = on; }

void appNextEffect() {
  int n = effectCount(), e = settings.effect;
  for (int k = 0; k < n; k++) {
    e = (e + 1) % n;
    if (appInPlaylist(e)) break;
  }
  appSelectEffect(e);
}

void appPrintNetworkStatus() {
#if NETWORK_ENABLED
  printWifiStatus();
#else
  Serial.println("WiFi: turned off in this build (NETWORK_ENABLED=0)");
#endif
}

void appSettingsChanged() {
  dirty = true;
  dirtyMs = millis();
}

// ------------------------------------------------------------ Arduino
void setup() {
  Serial.setRxBufferSize(4096);  // room for streamed frames while a frame renders
  Serial.begin(SERIAL_BAUD);
  for (int i = 0; i < 1024; i++) gammaLut[i] = (uint8_t)lroundf(255.f * powf(i / 1023.f, GAMMA));
  geomInit(geom, NUM_LEDS, TREE_X, TREE_Y, TREE_Z);

  // Every pixel goes out on the first output, so a second strip chained on
  // the end of the first works. The second strip's pixels also go out on the
  // second output, so it works plugged in there instead.
  FastLED.addLeds<WS2811, LED_DATA_PIN, LED_COLOR_ORDER>(leds, NUM_LEDS);
#if defined(LED_DATA_PIN_2) && STRIP2_LEDS > 0
  FastLED.addLeds<WS2811, LED_DATA_PIN_2, LED_COLOR_ORDER>(leds + STRIP1_LEDS, STRIP2_LEDS);
#endif
  FastLED.setBrightness(0);
  FastLED.clear(true);

  loadSettings();
  startEffect(settings.effect, false);

  Serial.printf("\nXmas tree: %d LEDs on GPIO %d, %d effects\n", NUM_LEDS, LED_DATA_PIN, effectCount());
  if (STRIP2_LEDS > 0) {
#ifdef LED_DATA_PIN_2
    Serial.printf("Strips: 0-%d first, %d-%d second (chained on the first, or on GPIO %d)\n", STRIP1_LEDS - 1,
                  STRIP1_LEDS, NUM_LEDS - 1, LED_DATA_PIN_2);
#else
    Serial.printf("Strips: 0-%d first, %d-%d second (chained on the first)\n", STRIP1_LEDS - 1, STRIP1_LEDS,
                  NUM_LEDS - 1);
#endif
  }
  if (BRIGHTNESS_SCALE < 1.f) Serial.printf("Test build: brightness scaled to %.0f%%\n", BRIGHTNESS_SCALE * 100);
#if NETWORK_ENABLED
  WiFi.persistent(false);
  WiFi.setHostname(HOSTNAME);
  WiFi.mode(WIFI_STA);
  WiFi.setSleep(false);  // lower latency for streamed frames
  if (strlen(WIFI_SSID)) {
    WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
    Serial.printf("WiFi: joining \"%s\"...\n", WIFI_SSID);
  }
#else
  WiFi.mode(WIFI_OFF);
  Serial.println("WiFi: off (NETWORK_ENABLED=0)");
#endif
  serialBegin();
  lastFrameMs = millis();
}

void loop() {
#if NETWORK_ENABLED
  wifiTick();
#endif
  serialPoll();
  scheduleTick();
  saveTick();

  uint32_t now = millis();
  if (now - lastFrameMs < FRAME_MS) {
    delay(1);
    return;
  }
  float dt = (now - lastFrameMs) / 1000.f;
  if (dt > 0.1f) dt = 0.1f;
  lastFrameMs = now;

  cycleTick(now);
  renderFrame(now, dt);
  stats.fps = stats.fps * 0.95f + (1.f / dt) * 0.05f;
}
