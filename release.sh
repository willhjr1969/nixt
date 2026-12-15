#!/bin/bash
# Builds Nixt on this Mac and sends it to TestFlight.
# Uses the App Store Connect key file if it finds one, otherwise the Apple account signed in to Xcode.
# The key stays on this Mac. It is only read by Apple's own tool.
set -eo pipefail
cd "$(dirname "$0")"
say() { printf '\n%s\n' "$*"; }
stop() { printf '\nSTOPPED: %s\n' "$*"; exit 1; }
KEY_ID="${KEY_ID:-7VXQPBY6CR}"
LOG="$HOME/nixt-release.log"; : > "$LOG"

[ "$(uname)" = Darwin ] || stop "This has to run on a Mac."
if [ -z "$DEVELOPER_DIR" ] && ! xcodebuild -version >/dev/null 2>&1; then
  for x in /Applications/Xcode*.app "$HOME"/Applications/Xcode*.app; do
    [ -d "$x/Contents/Developer" ] && export DEVELOPER_DIR="$x/Contents/Developer" && break
  done
fi
V=$(xcodebuild -version 2>/dev/null | awk 'NR==1{print $2}') || true
[ -n "$V" ] || stop "Xcode isn't ready. Install it from the App Store, open it once and accept its terms, then run this again."
[ "${V%%.*}" -ge 26 ] || stop "Xcode $V is too old for Apple. Update it in the App Store to version 26 or later."
command -v npm >/dev/null || stop "Node.js isn't installed. Get it from nodejs.org, then run this again."
say "Xcode $V found."

KEY=""
for d in "$HOME/Downloads" "$HOME/Desktop" "$HOME/Documents" "$HOME"; do
  for f in "$d/AuthKey_$KEY_ID"*; do
    if [ -f "$f" ] && grep -q "BEGIN PRIVATE KEY" "$f" 2>/dev/null; then KEY="$f"; break 2; fi
  done
done
AUTH=(-allowProvisioningUpdates)
if [ -n "$KEY" ] && [ -n "$ISSUER" ]; then
  say "Key file found."
  AUTH+=(-authenticationKeyPath "$KEY" -authenticationKeyID "$KEY_ID" -authenticationKeyIssuerID "$ISSUER")
else
  say "No key file found, so I'm using the Apple account signed in to Xcode."
fi

say "1 of 3: getting Nixt ready"
npm ci >> "$LOG" 2>&1 || stop "Setup failed. Send Claude the last lines of $LOG"
npm run sync >> "$LOG" 2>&1 || stop "Setup failed. Send Claude the last lines of $LOG"

OUT=$(mktemp -d); BUILD=$(date +%Y%m%d%H%M)
say "2 of 3: building. This takes about 5 minutes."
xcodebuild -project ios/App/App.xcodeproj -scheme App -configuration Release \
  -destination 'generic/platform=iOS' -archivePath "$OUT/Nixt.xcarchive" \
  CURRENT_PROJECT_VERSION="$BUILD" CODE_SIGNING_ALLOWED=NO archive >> "$LOG" 2>&1 \
  || { grep -E "error:" "$LOG" | sort -u | tail -5; stop "The build failed. Send Claude the lines above."; }

say "3 of 3: signing and sending to Apple"
cp ios/ExportOptions.plist "$OUT/options.plist"
/usr/libexec/PlistBuddy -c "Set :destination upload" "$OUT/options.plist"
xcodebuild -exportArchive -archivePath "$OUT/Nixt.xcarchive" -exportOptionsPlist "$OUT/options.plist" \
  -exportPath "$OUT/out" "${AUTH[@]}" >> "$LOG" 2>&1 \
  || { grep -iE "error" "$LOG" | sort -u | tail -5; stop "Apple didn't accept it. Send Claude the lines above."; }
say "SENT. Nixt build $BUILD is on its way to TestFlight. Apple usually needs a few minutes to process it."
