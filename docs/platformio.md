# Installing PlatformIO

PlatformIO builds the firmware and uploads it to the board. It downloads the
ESP32 compiler and the FastLED library by itself, at the exact versions this
project pins in `firmware/platformio.ini`:

| Package | Version |
|---|---|
| PlatformIO Core | 6.1 or later (tested with 6.2.0) |
| ESP32 platform (`espressif32`) | 6.13.0, which includes the Arduino ESP32 core 2.0.17 |
| FastLED | 3.10.3 |

You don't install the ESP32 platform or FastLED yourself; the first build
fetches them. Keep these versions as they are unless you're ready to fix
build errors: newer ESP32 platforms (Arduino core 3.x) change WiFi and web
server APIs that the firmware uses.

There are two ways to install PlatformIO. Pick one.

- **A. Visual Studio Code with the PlatformIO extension.** Easiest if you want
  an editor with build and upload buttons.
- **B. Command line only.** Lighter, and fine if you're happy in a terminal.

Both give you the `pio` command used throughout this repo's docs.

---

## A. Visual Studio Code

1. Install [Visual Studio Code](https://code.visualstudio.com/).
2. Open the **Extensions** panel (the squares icon on the left, or
   Ctrl+Shift+X / Cmd+Shift+X), search for **PlatformIO IDE**, and click
   **Install**.
3. Wait until the status bar says PlatformIO is ready. The first time, it
   installs its own Python environment and PlatformIO Core, which takes a few
   minutes. Restart VS Code when it asks.
4. Open the **`firmware` folder** of this repo: **File → Open Folder…** and
   choose `WS2811_LED_Christmas_Tree/firmware`.
   Open `firmware`, not the repo's top folder. PlatformIO only recognises a
   project when `platformio.ini` sits at the top of the opened folder.
5. Pick the board: click the environment name in the blue status bar at the
   bottom (it shows `Default` at first) and choose `env:sparkle_motion`.
   The ✓ (Build) and → (Upload) buttons then apply to that board.

To use `pio` commands from these docs inside VS Code, open a PlatformIO
terminal: the **PlatformIO** icon (the ant head) on the left →
**Quick Access → Miscellaneous → New Terminal**. A normal terminal may not
find `pio`, because the extension keeps it in its own folder (see
[Adding `pio` to your PATH](#adding-pio-to-your-path) if you want it everywhere).

---

## B. Command line

You need Python 3.8 or later. Check with `python3 --version`
(`python --version` on Windows). If you don't have it, install it from
[python.org](https://www.python.org/downloads/). On Windows, tick **Add
python.exe to PATH** in the installer.

The cleanest install is with **pipx**, which puts PlatformIO in its own
environment so it can't clash with other Python packages, including this
repo's tools.

**macOS** (with [Homebrew](https://brew.sh/)):

```bash
brew install pipx
```

```bash
pipx ensurepath
```

```bash
pipx install platformio
```

**Linux** (Debian, Ubuntu, Raspberry Pi OS):

```bash
sudo apt install pipx
```

```bash
pipx ensurepath
```

```bash
pipx install platformio
```

**Windows** (PowerShell):

```bash
python -m pip install --user pipx
```

```bash
python -m pipx ensurepath
```

```bash
pipx install platformio
```

Close and reopen the terminal so the new PATH takes effect, then check:

```bash
pio --version
```

It should print `PlatformIO Core, version 6.x`.

Avoid installing PlatformIO with your Linux distribution's package manager
(`apt install platformio`). Those packages are often years out of date.

---

## Set up the USB connection

The board shows up as a serial port when you plug it in with a USB-C data
cable. Some USB-C cables carry power only; if nothing appears, try another.

**Windows:** usually works straight away. If no new COM port appears in
Device Manager under **Ports (COM & LPT)**, install the driver for the board's
USB-to-serial chip. Adafruit's guide for the board names it (WCH CH34x or
Silicon Labs CP210x are the common ones).

**macOS:** usually works straight away. The port is called something like
`/dev/cu.usbserial-…` or `/dev/cu.wchusbserial…`.

**Linux:** give your user access to serial ports and install PlatformIO's
device rules, then log out and back in:

```bash
sudo usermod -a -G dialout $USER
```

```bash
curl -fsSL https://raw.githubusercontent.com/platformio/platformio-core/develop/platformio/assets/system/99-platformio-udev.rules | sudo tee /etc/udev/rules.d/99-platformio-udev.rules
```

```bash
sudo udevadm control --reload-rules && sudo udevadm trigger
```

(Arch-based systems use the `uucp` group instead of `dialout`.)

Check the board is visible:

```bash
pio device list
```

---

## First build

1. Get the code. Until the branch is merged into `main`, use `tree-starter`:

   ```bash
   git clone -b tree-starter https://github.com/ianrmurphy/WS2811_LED_Christmas_Tree.git
   ```

2. Add your WiFi details: copy `firmware/include/secrets.example.h` to
   `firmware/include/secrets.h` and edit it. Git ignores `secrets.h`, so your
   password won't be committed.

3. Build. The first build downloads about 1.3 GB of tools and libraries
   (the ESP32 compiler, Arduino core, FastLED) into `~/.platformio` and
   `firmware/.pio`, and takes
   a few minutes. Later builds take seconds.

   ```bash
   cd WS2811_LED_Christmas_Tree/firmware
   ```

   ```bash
   pio run -e sparkle_motion
   ```

   It should finish with `[SUCCESS]` and show RAM about 31% and flash about 68%.

4. Upload with the board plugged in over USB:

   ```bash
   pio run -e sparkle_motion -t upload
   ```

   If it can't connect ("Failed to connect to ESP32" or waiting for
   "Connecting…"), hold the board's **BOOT** button, start the upload, and
   let go once it starts writing.

5. Watch the board start up:

   ```bash
   pio device monitor
   ```

   It prints the LED count and data pin. Press Ctrl+C to exit.

From then on you can upload over WiFi instead of USB:

```bash
pio run -e sparkle_motion_ota -t upload
```

In VS Code, steps 3 to 5 are the ✓ (Build), → (Upload) and plug (Serial
Monitor) buttons in the status bar, with `env:sparkle_motion` selected.

---

## Troubleshooting

**`pio` is not recognised / command not found.** Reopen the terminal after
`pipx ensurepath`. If you installed through VS Code only, see the next section.

**Several serial ports, or the wrong one is picked.** List them with
`pio device list`, then name the right one:

```bash
pio run -e sparkle_motion -t upload --upload-port COM5
```

(On macOS or Linux use the `/dev/…` name instead of `COM5`.)

**Downloads fail at work or school.** PlatformIO fetches packages from
`api.registry.platformio.org` and `dl.registry.platformio.org`. A firewall
blocking those stops the first build. Try another network.

**Build errors in FastLED or the ESP32 core after changing `platformio.ini`.**
Put back `platform = espressif32@6.13.0` and `fastled/FastLED@3.10.3`, then
run `pio run -e sparkle_motion -t clean` and build again.

**OTA upload can't find `xmastree.local`.** Use the board's IP address
(shown on the serial monitor or your router's device list) instead:

```bash
pio run -e sparkle_motion_ota -t upload --upload-port 192.168.1.50
```

---

## Adding `pio` to your PATH

If you installed through VS Code and want `pio` in every terminal, add
PlatformIO's own folder to your PATH:

- **macOS / Linux:** add this line to `~/.zshrc` or `~/.bashrc`, then reopen the terminal:

  ```bash
  export PATH="$PATH:$HOME/.platformio/penv/bin"
  ```

- **Windows:** add `%USERPROFILE%\.platformio\penv\Scripts` to your user
  PATH (**Settings → System → About → Advanced system settings →
  Environment Variables**), then reopen the terminal.

## The Python tools

The mapping, preview and streaming tools in `tools/` are separate from
PlatformIO and use your normal Python. Python 3.10 or later is needed:

```bash
python3 -m pip install -r tools/requirements.txt
```

Using a virtual environment (`python3 -m venv .venv`) for these keeps them
apart from everything else.
