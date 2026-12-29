# BT Phone

[🇺🇸 English](README.md) | [🇧🇷 Português (BR)](README.pt-BR.md) | [🇪🇸 Español](README.es.md)

A lightweight Linux desktop app to **answer, reject, and place regular cellular phone calls from your PC** over Bluetooth using your computer's microphone and speakers/headset.

It connects natively to **PipeWire Telephony** (`org.pipewire.Telephony` / Bluetooth HFP) and **BlueZ OBEX** (`org.bluez.obex` / Bluetooth PBAP) — no `oFono`, no Android root, and no companion app required on your phone.

---

## Screenshots

| Dialer | Contacts (in-memory) | Recents (in-memory) |
| :---: | :---: | :---: |
| ![Dialer](screenshots/en/dialer.png) | ![Contacts](screenshots/en/contacts.png) | ![Recents](screenshots/en/recents.png) |

**Incoming & Active Call Popup (with live PC ↔ Phone audio toggle):**

![Call Popup](screenshots/en/call-popup.png)

---

## Transparency & AI Disclosure

- **Built with AI assistance:** This project (code, packaging script, and documentation) was created with the help of AI to solve a real day-to-day need on Linux and is shared publicly in the hope that it is useful to others.
- **Single-file source code:** The entire application lives in a single plain Python file ([`bt_phone.py`](bt_phone.py)) with no build step and everything in one place, making it straightforward to read and modify. There is no obfuscated code and no telemetry. The only network requests it makes are checking GitHub Releases (`api.github.com/repos/RixusDev/bt-phone/releases/latest`) and downloading the update when you approve it.
- **Privacy by design:** Contacts and call history are fetched directly from the connected phone over Bluetooth PBAP, kept **only in RAM**, and automatically cleared when the phone disconnects. Only optional app preferences (ringtone, volume, language, KDE Connect toggle) are saved in `~/.config/bt-phone/settings.json` when changed, and can be wiped in one click from **Settings (`⚙`)**.
- **Provided "as is":** Released under the [MIT License](LICENSE) with no warranty. Tested primarily on **CachyOS / KDE Plasma (Wayland)** with **PipeWire 1.6** and Android (Samsung). Feedback, bug reports, and pull requests are welcome.

---

## Features

- **System tray daemon & Do Not Disturb:** Stays running quietly in the system tray (supports `--minimized`, one-click autostart in **Settings `⚙`**, and a quick **Do Not Disturb** toggle in the tray menu to pause call popups and PC ringtones during meetings or games).
- **Incoming call popup & interactive desktop notifications:** Always-on-top window with caller name/number, **Answer / Reject**, call timer, **Mute**, **DTMF keypad**, clickable **Answer / Reject** buttons directly on native KDE/desktop notifications, persistent missed call alerts with a **Call back** action, and an in-RAM unread counter on the **Recents** tab.
- **Phone battery, multi-phone selector & auto-reconnect:** Shows Bluetooth phone battery (`org.bluez.Battery1`) in the top bar when exposed, switches cleanly between multiple connected phones, and automatically recovers after Bluetooth drops or system suspend (with a one-click **Reconnect** action).
- **Smart audio routing (`RejectSCO`):**
  - Answer on your **phone** → call audio stays on the phone.
  - Answer or dial from your **PC** → call audio routes automatically to the PC.
  - Live toggle button during calls to switch audio **PC ↔ Phone** anytime.
- **Simple dialer:** Numeric keypad with physical keyboard support, automatic cleanup when pasting formatted numbers (e.g. `+55 (11) 99999-1234`), and **Enter** to dial.
- **Optional KDE Connect integration:** Automatically enabled if KDE Connect is running (and toggleable anytime from **Settings (`⚙`)** or the tray menu). Displays phone battery status and quick actions for **SMS** (`kdeconnect-sms`), **Ring phone**, **Ping**, **Send multiple files**, and **Send clipboard text/links**.
- **Optional Wayland global shortcuts:** Opt-in (disabled by default) `Ctrl+Alt+A` / `Ctrl+Alt+R` via the XDG `GlobalShortcuts` portal when supported by your compositor.
- **In-memory Contacts & Recents:** Loads contacts and the last 50 calls via Bluetooth PBAP; cleared immediately on disconnect.
- **Built-in GitHub updater:** Automatically checks GitHub Releases using `ETag` caching (can be disabled in **Settings `⚙`** for 100% offline use), filters AppImages by CPU architecture, shows a **What's new** changelog dialog, checks write permissions before downloading, verifies the **SHA-256 checksum** (or Python syntax in source mode), and confirms before restarting during an active call.
- **Multilingual UI (English, Portuguese & Spanish):** Automatically follows your system locale (`pt_*` → Portuguese, `es_*` → Spanish, all other locales → English), with a live language switcher in the system tray menu (or `--lang=en`, `--lang=pt`, `--lang=es`).
- **Built-in Help, Shortcuts & Diagnostics (`?` button):** Includes a dedicated **Shortcuts** tab plus live system checks for PipeWire Telephony, Bluetooth adapter/HFP, connected phone, BlueZ OBEX, Contacts access (PBAP), audio tools (`wpctl`/`pactl`), optional KDE Connect, and the Wayland `GlobalShortcuts` portal — with a **Copy diagnostics** button (anonymized, no personal data) for bug reports.
- **Settings (`⚙` button) & Optional PC Ringtone:** Toggle incoming call ringtone on the PC (4 built-in tones + custom `.wav`/`.ogg`/`.mp3`/`.flac` file picker, volume slider, test button), toggle KDE Connect, autostart, auto-updates, and Wayland shortcuts, and manage data with separate buttons to **Clear temp files**, **Reset settings**, or **Uninstall & delete everything (includes AppImage)**.
- **Lightweight:** ~40 MB RAM and ~0 MB VRAM (pure PyQt6 `QWidget`, no Electron/WebEngine).

## Requirements

- Linux with **PipeWire 1.4+**, **WirePlumber 0.5+** (with `org.pipewire.Telephony` enabled), and **BlueZ** (`obexd`) — works out of the box on **CachyOS**, **Arch Linux**, **EndeavourOS**, and other modern rolling distros.
- Bluetooth adapter on the PC.
- **System Python dependencies** *(the AppImage is kept lightweight at ~1 MB by using your system's Python/Qt instead of bundling a ~100 MB runtime)*:
  - Python 3, `PyQt6`, and `dbus-python` (needed for both the AppImage and running from source)
  - `fuse2` (only needed to run the `.AppImage`)
  ```bash
  # Arch / CachyOS
  sudo pacman -S python-pyqt6 python-dbus fuse2

  # Debian 13 (Trixie) / Raspberry Pi OS (ARM64) — run directly from source
  sudo apt install python3-pyqt6 python3-dbus bluez pipewire wireplumber
  python3 bt_phone.py
  ```
  > **Note for Debian / Raspberry Pi:** **PipeWire 1.4+** (e.g. Debian 13 Trixie or newer) is required for native `org.pipewire.Telephony`. Since the release AppImage is currently `x86_64`, run `python3 bt_phone.py` directly on ARM64 / Raspberry Pi.

## Verified Compatibility

| Distro / Desktop | Arch | Phone | Headset / Audio | Result |
| :--- | :--- | :--- | :--- | :--- |
| CachyOS / KDE Plasma 6 (Wayland) | x86_64 | Samsung Galaxy S23 FE (Android) | PC mic + speakers/wired headset | ✅ Verified (calls, PC ↔ Phone audio, contacts, recents, KDE Connect) |

*Tested on another distro, desktop, iPhone, or Raspberry Pi? Open an issue or PR to add your report!*

## Usage

1. Download `BT-Phone-x86_64.AppImage` from the [Releases](https://github.com/RixusDev/bt-phone/releases) page (or run `python3 bt_phone.py` directly from source).
2. Make the AppImage executable and run it:
   ```bash
   chmod +x BT-Phone-x86_64.AppImage
   ./BT-Phone-x86_64.AppImage
   ```
3. Pair your phone with your PC over Bluetooth.
4. Configure the Bluetooth permissions on your phone:
   - **Android:** open **Settings → Bluetooth** → tap the **gear icon** next to your PC:
     - **Phone calls:** **ON** *(required to answer and place calls)*
     - **Contact sharing / access:** **ON** *(required for Contacts, Recents, and caller ID)*
     - **Media audio:** **OFF** *(optional/recommended so videos and music keep playing on your phone)*
   - **iPhone (iOS):** open **Settings → Bluetooth** → tap the **`(i)` icon** next to your PC:
     - **Sync Contacts:** **ON** *(enable Recents and All Contacts; calls work automatically via standard HFP — community testing on iOS is welcome)*
5. Click the **`?`** button in the top bar (or **Help & Diagnostics** in the tray menu) anytime to run a live system check and see step-by-step fixes if anything is misconfigured.

### Autostart on login

Open **Settings (`⚙`)** and enable **Start minimized in system tray on login** (creates `~/.config/autostart/bt-phone.desktop` with `--minimized` automatically). You can also add `BT-Phone-x86_64.AppImage --minimized` manually in **System Settings → Autostart**.

## Troubleshooting

- **Phone is paired, but BT Phone doesn't detect it:**
  - Verify your phone has **Phone calls** enabled in the Bluetooth settings for your PC.
  - Check that PipeWire's Telephony service is active:
    ```bash
    busctl --user list | grep -i telephony
    bluetoothctl show | grep -i handsfree
    ```
  - If `org.pipewire.Telephony` is missing, your PipeWire version is likely older than 1.4 or `hfp_hf` is not enabled in WirePlumber.
- **Contacts or Recents are empty / timed out:**
  - Enable **Contact sharing / access** in your phone's Bluetooth settings for your PC, then click **Refresh**.
  - Verify BlueZ OBEX is running: `busctl --user list | grep -i obex`.
- **Call audio goes to the wrong device:**
  - Use the **PC ↔ Phone** audio toggle button directly on the call popup.
  - Make sure your preferred microphone and speakers/headset are set as the default devices in your system audio settings.

## Uninstall

Open **Settings (`⚙`)** and click **Uninstall & delete everything (includes AppImage)** — it safely closes BT Phone and removes temporary files, `~/.config/bt-phone/`, menu/autostart shortcuts, icon, and the `.AppImage` file itself. You can also clear only temporary files or reset settings separately without uninstalling.

## Building the AppImage

```bash
chmod +x build-appimage.sh
./build-appimage.sh
```

## License

[MIT](LICENSE)
