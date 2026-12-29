#!/bin/sh
# Starts Aladdone. The Claude app copies the plugin to the computer a conversation runs on; if the program is not there yet, it is downloaded and checked first.
set -eu
D=$(cd "$(dirname "$0")" && pwd); VERSION=$(cat "$D/VERSION"); S="$(uname -s)-$(uname -m)"; FROM="${ALADDONE_FROM:-https://github.com/callzhang/aladdone/releases/download/v$VERSION}"
APP="$HOME/.local/share/aladdone-app"; P="$APP/aladdone"; PART="$P.$VERSION.part"; BUSY="$APP/downloading"
SUM=$(grep "^$S " "$D/programs.txt" | cut -d' ' -f2); [ -n "$SUM" ] || { echo "Aladdone has no program for $S." >&2; exit 1; }
right(){ [ -f "$1" ] && [ "$(if command -v sha256sum >/dev/null; then sha256sum "$1"; else shasum -a 256 "$1"; fi | cut -d' ' -f1)" = "$SUM" ]; }
if [ "${1:-}" = --download ]; then          # goes on when the conversation that started it gives up waiting; one at a time
  trap '' INT TERM HUP
  until ln -s $$ "$BUSY" 2>/dev/null; do if kill -0 "$(readlink "$BUSY")" 2>/dev/null; then sleep 1; else rm -f "$BUSY"; fi; done
  if ! right "$P"; then
    right "$PART" || curl -fsSL --retry 3 --connect-timeout 20 --speed-limit 1000 --speed-time 60 -C - -o "$PART" "$FROM/aladdone-$S" || { rm -f "$BUSY"; exit 1; }
    if right "$PART"; then chmod +x "$PART"; mv -f "$PART" "$P"; else rm -f "$PART"; fi
  fi
  rm -f "$BUSY"; exit 0
fi
if ! right "$P"; then
  echo "Downloading Aladdone $VERSION for this computer" >&2; mkdir -p "$APP"; sh "$0" --download >&2 & wait $! || true
  right "$P" || { echo "The download of Aladdone did not work; it goes on the next time." >&2; exit 1; }
fi
exec "$P" "$@"
