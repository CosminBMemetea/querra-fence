#!/bin/bash
# Builds "Querra Label.app", the labelling page (tools/label_drafts.py serve) as a Mac app, and a zip of it.
#
#   packaging/mac/build.sh             -> packaging/mac/dist/Querra Label.app and Querra-Label-<version>.zip
#   packaging/mac/build.sh --install   ... and copies the app to ~/Applications (no admin password needed)
#
# The app carries its own copy of tools/label_drafts.py and tools/label_ui.html, so it works without the repo; only
# reviewing needs it (drafting frames with a model still runs from the repo, with the training venv). It uses the
# Mac's Python 3 (standard library only). Rebuild after changing either tool.
set -eu
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(cd "$HERE/../.." && pwd)"
VERSION="$(cat "$HERE/VERSION")"
DIST="$HERE/dist"
APP="$DIST/Querra Label.app"
R="$APP/Contents/Resources"

rm -rf "$APP"
mkdir -p "$DIST"
osacompile -o "$APP" "$HERE/label/main.applescript"
mkdir -p "$R/tools"
cp "$ROOT/tools/label_drafts.py" "$ROOT/tools/label_ui.html" "$R/tools/"
cp "$HERE/label/start.sh" "$HERE/label/sets.sh" "$R/"
chmod +x "$R/start.sh" "$R/sets.sh"

# the project icon (the Jetson launcher's) as applet.icns
ICONSET="$(mktemp -d)/applet.iconset"
mkdir -p "$ICONSET"
SRC="$ROOT/packaging/deb/icons/querra-fence-512.png"
for s in 16 32 128 256 512; do
  sips -z $s $s "$SRC" --out "$ICONSET/icon_${s}x${s}.png" >/dev/null
  d=$((s * 2)); [ $d -le 512 ] && sips -z $d $d "$SRC" --out "$ICONSET/icon_${s}x${s}@2x.png" >/dev/null
done
iconutil -c icns "$ICONSET" -o "$R/applet.icns"
rm -rf "$(dirname "$ICONSET")"

P="$APP/Contents/Info.plist"
/usr/libexec/PlistBuddy -c "Set :CFBundleName Querra Label" "$P"
/usr/libexec/PlistBuddy -c "Add :CFBundleIdentifier string io.github.cosminbmemetea.querra-label" "$P" 2>/dev/null \
  || /usr/libexec/PlistBuddy -c "Set :CFBundleIdentifier io.github.cosminbmemetea.querra-label" "$P"
/usr/libexec/PlistBuddy -c "Add :CFBundleShortVersionString string $VERSION" "$P" 2>/dev/null \
  || /usr/libexec/PlistBuddy -c "Set :CFBundleShortVersionString $VERSION" "$P"
/usr/libexec/PlistBuddy -c "Add :CFBundleVersion string $VERSION" "$P" 2>/dev/null \
  || /usr/libexec/PlistBuddy -c "Set :CFBundleVersion $VERSION" "$P"
rm -f "$R/Assets.car"                                  # the default applet icon would win over applet.icns
/usr/libexec/PlistBuddy -c "Delete :CFBundleIconName" "$P" 2>/dev/null || true
codesign --force --deep --sign - "$APP" 2>/dev/null     # re-seal (ad hoc) after changing the bundle
touch "$APP"

rm -f "$DIST/Querra-Label-$VERSION.zip"
ditto -c -k --keepParent "$APP" "$DIST/Querra-Label-$VERSION.zip"
echo "built $APP ($VERSION) and $DIST/Querra-Label-$VERSION.zip"

if [ "${1:-}" = "--install" ]; then
  mkdir -p "$HOME/Applications"
  rm -rf "$HOME/Applications/Querra Label.app"
  ditto "$APP" "$HOME/Applications/Querra Label.app"
  echo "installed in ~/Applications/Querra Label.app (Launchpad, Spotlight: Querra Label)"
fi
