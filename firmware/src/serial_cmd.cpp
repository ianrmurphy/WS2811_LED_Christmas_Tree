#include "serial_cmd.h"

#include <Arduino.h>
#include <ctype.h>

#include "app.h"
#include "config.h"
#include "effects.h"
#include "frame_parser.h"
#include "stream.h"

namespace {

char line[64];
size_t len = 0;
bool lastWasCR = false;

// Binary frames on the same port.
uint8_t rawFrame[NUM_LEDS * 3];
bool inFrame = false, frameDone = false;
uint32_t usbFrames = 0, usbBadFrames = 0;
uint32_t lastByteMs = 0;
void onSerialFrame(const uint8_t* rgb, uint32_t count, void*) {
  streamAcceptFrame(rgb, count);
  frameDone = true;
  usbFrames++;
}
FrameParser frameParser(rawFrame, NUM_LEDS, onSerialFrame, nullptr);

// Lower case with spaces, hyphens and underscores removed, for name matching.
void squash(const char* in, char* out, size_t outSize) {
  size_t n = 0;
  for (; *in && n + 1 < outSize; in++) {
    if (*in == ' ' || *in == '-' || *in == '_') continue;
    out[n++] = (char)tolower((unsigned char)*in);
  }
  out[n] = 0;
}

int findEffect(const char* arg) {
  char* end = nullptr;
  long num = strtol(arg, &end, 10);
  if (end != arg && *end == 0) return (num >= 0 && num < effectCount()) ? (int)num : -1;
  char want[40], name[40];
  squash(arg, want, sizeof(want));
  if (!want[0]) return -1;
  for (int i = 0; i < effectCount(); i++) {  // whole name first, then prefix
    squash(effectAt(i)->name(), name, sizeof(name));
    if (strcmp(name, want) == 0) return i;
  }
  for (int i = 0; i < effectCount(); i++) {
    squash(effectAt(i)->name(), name, sizeof(name));
    if (strncmp(name, want, strlen(want)) == 0) return i;
  }
  return -1;
}

int playlistSize() {
  int k = 0;
  for (int i = 0; i < effectCount(); i++) k += appInPlaylist(i);
  return k;
}

void printPlaylist() {
  if (settings.cycle) {
    Serial.printf("playlist on, next effect every %u s:\n", settings.cycleSeconds);
  } else {
    Serial.println("playlist off (cycle on to start it):");
  }
  for (int i = 0; i < effectCount(); i++) {
    if (appInPlaylist(i)) Serial.printf("%s%2d  %s\n", i == settings.effect ? "> " : "  ", i, effectAt(i)->name());
  }
  if (!appInPlaylist(settings.effect)) {
    Serial.printf("showing %d \"%s\", which isn't in the playlist, so it stays on until you change it\n",
                  settings.effect, effectAt(settings.effect)->name());
  }
}

// "0 2 5-8, candy cane, fire" -> bit mask. Prints a message and returns false
// on anything it doesn't recognise.
bool parseEffects(char* arg, uint32_t& mask) {
  mask = 0;
  char* save = nullptr;
  for (char* piece = strtok_r(arg, ",", &save); piece; piece = strtok_r(nullptr, ",", &save)) {
    while (*piece == ' ') piece++;
    size_t n = strlen(piece);
    while (n > 0 && piece[n - 1] == ' ') piece[--n] = 0;
    if (!n) continue;
    if (strspn(piece, "0123456789 -") == n) {  // numbers and ranges
      char* save2 = nullptr;
      for (char* tok = strtok_r(piece, " ", &save2); tok; tok = strtok_r(nullptr, " ", &save2)) {
        char* end = nullptr;
        long a = strtol(tok, &end, 10), b = a;
        if (end != tok && *end == '-') b = strtol(end + 1, &end, 10);
        if (end == tok || *end || a < 0 || b < a || b >= effectCount()) {
          Serial.printf("\"%s\" isn't an effect number (0-%d) or range like 2-5\n", tok, effectCount() - 1);
          return false;
        }
        for (long i = a; i <= b; i++) mask |= 1u << i;
      }
    } else {
      int e = findEffect(piece);
      if (e < 0) {
        Serial.printf("no effect \"%s\"; type list to see them\n", piece);
        return false;
      }
      mask |= 1u << e;
    }
  }
  return true;
}

void playlistCommand(char* arg) {
  if (!*arg) {
    printPlaylist();
    return;
  }
  char* rest = strchr(arg, ' ');
  if (rest) {
    *rest++ = 0;
  } else {
    rest = arg + strlen(arg);
  }
  uint32_t mask = 0, next;
  if (!strcmp(arg, "default") || !strcmp(arg, "all") || !strcmp(arg, "reset")) {
    next = defaultPlaylist();
  } else if (!strcmp(arg, "add")) {
    if (!parseEffects(rest, mask)) return;
    next = settings.playlist | mask;
  } else if (!strcmp(arg, "remove") || !strcmp(arg, "rm") || !strcmp(arg, "del")) {
    if (!parseEffects(rest, mask)) return;
    next = settings.playlist & ~mask;
  } else {
    if (rest > arg + strlen(arg)) rest[-1] = ' ';  // undo the split: it's all one list
    if (!parseEffects(arg, mask)) return;
    next = mask;
  }
  if (!next) {
    Serial.println("the playlist needs at least one effect");
    return;
  }
  settings.playlist = next;
  appSettingsChanged();
  printPlaylist();
}

void printStatus() {
  Serial.printf("power %s, effect %d \"%s\", brightness %u/255\n", settings.power ? "on" : "off", settings.effect,
                effectAt(settings.effect)->name(), settings.brightness);
  if (settings.cycle) {
    Serial.printf("playlist on, %d effects, next effect every %u s\n", playlistSize(), settings.cycleSeconds);
  } else {
    Serial.println("playlist off");
  }
  Serial.printf("%d LEDs on GPIO %d, about %.1f A, %.0f fps%s\n", NUM_LEDS, LED_DATA_PIN, stats.milliamps / 1000.f,
                stats.fps, stats.streaming ? ", showing streamed frames" : "");
  if (STRIP2_LEDS > 0) Serial.printf("strips: 0-%d first, %d-%d second\n", STRIP1_LEDS - 1, STRIP1_LEDS, NUM_LEDS - 1);
  if (BRIGHTNESS_SCALE < 1.f) Serial.printf("test build: brightness scaled to %.0f%%\n", BRIGHTNESS_SCALE * 100);
  Serial.printf("streamed frames received: %u over USB (%u rejected), %u in total\n", (unsigned)usbFrames, (unsigned)usbBadFrames,
                (unsigned)stats.streamFrames);
}

void printList() {
  for (int i = 0; i < effectCount(); i++) {
    Serial.printf("%s%2d  %s%s\n", i == settings.effect ? "> " : "  ", i, effectAt(i)->name(),
                  appInPlaylist(i) ? "" : "  (not in playlist)");
  }
}

void printHelp() {
  Serial.println(
      "Commands:\n"
      "  status                 current settings (or just press Enter)\n"
      "  list                   effects with their numbers\n"
      "  effect <number|name>   e.g. effect 2, effect candy cane\n"
      "  next                   next effect in the playlist\n"
      "  brightness <1-255>     e.g. brightness 80\n"
      "  on | off               switch the LEDs on or off\n"
      "  cycle on|off|<secs>    automatic playlist, e.g. cycle 90\n"
      "  playlist               effects in the playlist\n"
      "  playlist 0 2 5-8       choose them by number or name, e.g. playlist fire, snowfall\n"
      "  playlist add|remove .. add or remove some, e.g. playlist remove 4\n"
      "  playlist default       all effects except the tests\n"
      "  wifi                   WiFi status\n"
      "  help                   this list");
}

bool isOn(const char* a) { return !strcmp(a, "on") || !strcmp(a, "1") || !strcmp(a, "yes"); }
bool isOff(const char* a) { return !strcmp(a, "off") || !strcmp(a, "0") || !strcmp(a, "no"); }

void run(char* cmdline) {
  for (char* p = cmdline; *p; p++) *p = (char)tolower((unsigned char)*p);
  while (*cmdline == ' ') cmdline++;
  char* arg = strchr(cmdline, ' ');
  if (arg) {
    *arg++ = 0;
    while (*arg == ' ') arg++;
  } else {
    arg = cmdline + strlen(cmdline);
  }
  const char* cmd = cmdline;

  if (!*cmd || !strcmp(cmd, "status")) {
    printStatus();
  } else if (!strcmp(cmd, "help") || !strcmp(cmd, "?")) {
    printHelp();
  } else if (!strcmp(cmd, "list") || !strcmp(cmd, "effects")) {
    printList();
  } else if (!strcmp(cmd, "effect") || !strcmp(cmd, "e")) {
    int e = findEffect(arg);
    if (e < 0) {
      Serial.printf("no effect \"%s\"; type list to see them\n", arg);
      return;
    }
    appSelectEffect(e);
    Serial.printf("effect %d \"%s\"\n", e, effectAt(e)->name());
  } else if (!strcmp(cmd, "next") || !strcmp(cmd, "n")) {
    appNextEffect();
    Serial.printf("effect %d \"%s\"\n", settings.effect, effectAt(settings.effect)->name());
  } else if (!strcmp(cmd, "brightness") || !strcmp(cmd, "b")) {
    long b = strtol(arg, nullptr, 10);
    if (b < 1 || b > 255) {
      Serial.println("brightness needs a number from 1 to 255");
      return;
    }
    settings.brightness = (uint8_t)b;
    appSettingsChanged();
    Serial.printf("brightness %ld/255\n", b);
  } else if (!strcmp(cmd, "on") || !strcmp(cmd, "off")) {
    appSetPower(cmd[1] == 'n');
    appSettingsChanged();
    Serial.printf("power %s\n", cmd);
  } else if (!strcmp(cmd, "power")) {
    if (!isOn(arg) && !isOff(arg)) {
      Serial.println("use: power on | power off");
      return;
    }
    appSetPower(isOn(arg));
    appSettingsChanged();
    Serial.printf("power %s\n", settings.power ? "on" : "off");
  } else if (!strcmp(cmd, "cycle")) {
    long secs = strtol(arg, nullptr, 10);
    if (isOn(arg)) {
      settings.cycle = true;
    } else if (isOff(arg)) {
      settings.cycle = false;
    } else if (secs >= 5 && secs <= 3600) {
      settings.cycle = true;
      settings.cycleSeconds = (uint16_t)secs;
    } else {
      Serial.println("use: cycle on | cycle off | cycle <5-3600 seconds>");
      return;
    }
    appSettingsChanged();
    if (settings.cycle) {
      Serial.printf("playlist on, every %u s\n", settings.cycleSeconds);
    } else {
      Serial.println("playlist off");
    }
  } else if (!strcmp(cmd, "playlist") || !strcmp(cmd, "p")) {
    playlistCommand(arg);
  } else if (!strcmp(cmd, "wifi")) {
    appPrintNetworkStatus();
  } else {
    Serial.printf("unknown command \"%s\"; type help\n", cmd);
  }
}

}  // namespace

void serialBegin() { Serial.printf("Type help for commands (USB serial, %d baud).\n", SERIAL_BAUD); }

void serialPoll() {
  if (inFrame && millis() - lastByteMs > 500) {  // half a frame then silence: give up on it
    usbBadFrames++;
    inFrame = false;
    frameParser.reset();
  }
  while (Serial.available() > 0) {
    int ci = Serial.read();
    if (ci < 0) break;
    lastByteMs = millis();
    if (inFrame || ci == FrameParser::CMD_PIXELDATA64) {  // 0x03 can't be typed: a frame starts
      if (!inFrame) len = 0;                                // drop any half-typed command
      inFrame = true;
      frameDone = false;
      uint8_t b = (uint8_t)ci;
      if (!frameParser.feed(&b, 1)) {
        usbBadFrames++;
        frameParser.reset();
        inFrame = false;
      } else if (frameDone) {
        inFrame = false;
      }
      continue;
    }
    char c = (char)ci;
    if (c == '\n' && lastWasCR) {  // CR LF counts as one line end
      lastWasCR = false;
      continue;
    }
    lastWasCR = (c == '\r');
    if (c == '\r' || c == '\n') {
      Serial.println();
      line[len] = 0;
      run(line);
      len = 0;
    } else if (c == 8 || c == 127) {  // backspace
      if (len > 0) {
        len--;
        Serial.print("\b \b");
      }
    } else if (isprint((unsigned char)c) && len + 1 < sizeof(line)) {
      line[len++] = c;
      Serial.print(c);  // echo, since the monitor doesn't
    }
  }
}
