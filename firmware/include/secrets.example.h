// Copy this file to secrets.h (which git ignores) and fill in your WiFi details.
// Without secrets.h the tree still builds and runs, using only its own
// access point (see AP_SSID in config.h).
#pragma once

#define WIFI_SSID "your-network"
#define WIFI_PASSWORD "your-password"

// Optional: password for over-the-air firmware updates. Leave empty for none.
#define OTA_PASSWORD ""
