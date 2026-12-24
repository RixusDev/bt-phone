#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

APPDIR="$SCRIPT_DIR/AppDir"
APPIMAGETOOL="$SCRIPT_DIR/appimagetool-x86_64.AppImage"
RUNTIME="$SCRIPT_DIR/runtime-x86_64"
OUTPUT="$SCRIPT_DIR/BT-Phone-x86_64.AppImage"

rm -rf "$APPDIR"
mkdir -p "$APPDIR/usr/bin"

cp bt_phone.py "$APPDIR/usr/bin/bt_phone.py"
cp icon.svg "$APPDIR/usr/bin/icon.svg"
cp icon.svg "$APPDIR/bt-phone.svg"
chmod +x "$APPDIR/usr/bin/bt_phone.py"

cat > "$APPDIR/AppRun" <<'EOF'
#!/bin/sh
HERE="$(dirname "$(readlink -f "${0}")")"
exec /usr/bin/python3 "${HERE}/usr/bin/bt_phone.py" "$@"
EOF
chmod +x "$APPDIR/AppRun"

cat > "$APPDIR/bt-phone.desktop" <<'EOF'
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
