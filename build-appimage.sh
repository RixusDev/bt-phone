#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

APPDIR="$SCRIPT_DIR/AppDir"
APPIMAGETOOL="$SCRIPT_DIR/appimagetool-x86_64.AppImage"
RUNTIME="$SCRIPT_DIR/runtime-x86_64"
OUTPUT="$SCRIPT_DIR/BT-Phone-x86_64.AppImage"

rm -rf "$APPDIR"
mkdir -p "$APPDIR/usr/bin" "$APPDIR/usr/share/metainfo" "$APPDIR/usr/share/applications"

cp bt_phone.py "$APPDIR/usr/bin/bt_phone.py"
cp icon.svg "$APPDIR/usr/bin/icon.svg"
cp icon.svg "$APPDIR/bt-phone.svg"
chmod +x "$APPDIR/usr/bin/bt_phone.py"

APP_VER="$(grep -m1 '^APP_VERSION' bt_phone.py | sed -E 's/.*"([^"]+)".*/\1/' || echo "1.8.0")"
APP_ID="io.github.rixusdev.BTPhone"

cat > "$APPDIR/AppRun" <<'EOF'
#!/bin/sh
HERE="$(dirname "$(readlink -f "${0}")")"
exec /usr/bin/python3 "${HERE}/usr/bin/bt_phone.py" "$@"
EOF
chmod +x "$APPDIR/AppRun"

cat > "$APPDIR/${APP_ID}.desktop" <<'EOF'
[Desktop Entry]
Type=Application
Name=BT Phone
GenericName=Discador Bluetooth
Comment=Atenda e faça ligações normais do celular pelo PC via Bluetooth
Exec=bt-phone
Icon=bt-phone
Terminal=false
Categories=Network;Telephony;
StartupWMClass=bt-phone
EOF
cp "$APPDIR/${APP_ID}.desktop" "$APPDIR/usr/share/applications/${APP_ID}.desktop"

cat > "$APPDIR/usr/share/metainfo/${APP_ID}.appdata.xml" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<component type="desktop-application">
  <id>${APP_ID}</id>
  <metadata_license>MIT</metadata_license>
  <project_license>MIT</project_license>
  <name>BT Phone</name>
  <summary>Lightweight Linux Bluetooth phone dialer and call manager for PipeWire</summary>
  <developer id="io.github.rixusdev">
    <name>RixusDev</name>
  </developer>
  <description>
    <p>Answer, reject, and place regular cellular phone calls from your Linux PC over Bluetooth (HFP/PBAP) using PipeWire Telephony and BlueZ OBEX, keeping contacts and call history strictly in RAM.</p>
  </description>
  <launchable type="desktop-id">${APP_ID}.desktop</launchable>
  <url type="homepage">https://github.com/RixusDev/bt-phone</url>
  <content_rating type="oars-1.1"/>
  <releases>
    <release version="${APP_VER}" date="$(date -u +%Y-%m-%d)"/>
  </releases>
</component>
EOF

if command -v rsvg-convert >/dev/null 2>&1; then
  rsvg-convert -w 256 -h 256 icon.svg -o "$APPDIR/bt-phone.png"
else
  QT_QPA_PLATFORM=offscreen python3 -c "
from PyQt6.QtWidgets import QApplication
from PyQt6.QtGui import QIcon
app = QApplication([])
pm = QIcon('icon.svg').pixmap(256, 256)
pm.save('AppDir/bt-phone.png', 'PNG')
"
fi

if [ ! -f "$APPIMAGETOOL" ]; then
  curl -fL -o "$APPIMAGETOOL" \
    https://github.com/AppImage/appimagetool/releases/download/continuous/appimagetool-x86_64.AppImage
  chmod +x "$APPIMAGETOOL"
fi

if [ ! -f "$RUNTIME" ]; then
  curl -fL -o "$RUNTIME" \
    https://github.com/AppImage/type2-runtime/releases/download/continuous/runtime-x86_64
fi

ARCH=x86_64 "$APPIMAGETOOL" --appimage-extract-and-run --runtime-file "$RUNTIME" "$APPDIR" "$OUTPUT"
chmod +x "$OUTPUT"
sha256sum "$(basename "$OUTPUT")" > "${OUTPUT}.sha256"
echo "AppImage gerado em: $OUTPUT"
echo "Checksum SHA-256 gerado em: ${OUTPUT}.sha256"
