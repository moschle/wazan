#!/bin/bash
# Legt ~/Applications/wazan.app an: Doppelklick startet wazan im eigenen Fenster.
# Beim ersten Start wird .venv im Projektordner eingerichtet (einige Minuten).
set -e
REPO="$(cd "$(dirname "$0")/.." && pwd)"
APP="$HOME/Applications/wazan.app"
mkdir -p "$APP/Contents/MacOS" "$APP/Contents/Resources"
cat > "$APP/Contents/MacOS/wazan" <<EOS
#!/bin/bash
export PATH=/opt/homebrew/bin:/usr/local/bin:\$PATH
cd "$REPO"
exec python3 wazan_app.py >> "\$HOME/Library/Logs/wazan.log" 2>&1
EOS
chmod +x "$APP/Contents/MacOS/wazan"
cp "$REPO/assets/wazan.icns" "$APP/Contents/Resources/wazan.icns"
cat > "$APP/Contents/Info.plist" <<EOS
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
<key>CFBundleName</key><string>wazan</string>
<key>CFBundleIdentifier</key><string>org.wazan.app</string>
<key>CFBundleExecutable</key><string>wazan</string>
<key>CFBundlePackageType</key><string>APPL</string>
<key>CFBundleIconFile</key><string>wazan</string>
<key>CFBundleShortVersionString</key><string>2.0</string>
</dict></plist>
EOS
touch "$APP"
echo "angelegt: $APP"
