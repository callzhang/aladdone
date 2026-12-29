#!/bin/sh
# Installs Aladdone for Claude Code: downloads the program for this computer, with a progress bar, and registers it as a plugin.
#   curl -fsSL https://github.com/callzhang/aladdone/releases/latest/download/install.sh | sh
#   ... | sh -s -- --desktop          also installs Cua Driver (https://github.com/trycua/cua, MIT), for programs outside the browser; macOS 14 or newer
#   ... | sh -s -- --config llm_url=http://my-server:8000/v1 --config llm_model=my-model
# Everything goes to ~/.local/share/aladdone-app. Run it again to update or repair.
set -eu
VERSION=0.2.0
SUMS="Darwin-arm64 f298158b4d1e09fe0bcae25c92501f15808c831a4bb50b28897a849b9bf03d14 25
Darwin-x86_64 c77163fe2ddf5dd3d5287f7d7573a712735006eb222095076fd13b3ed1baa9da 27
Linux-x86_64 daaa527e71b0f227d03e2fee890a1a07864bbfbcd5c0d85715de66d1719d31f8 53"          # with each release: the SHA-256 of its programs, and MB
OURS=$(echo "$SUMS" | grep "^$(uname -s)-$(uname -m) ") || { echo "Aladdone has no program for $(uname -s) $(uname -m)." >&2; exit 1; }
SUM=$(echo "$OURS" | cut -d' ' -f2); MB=$(echo "$OURS" | cut -d' ' -f3)
FILE="aladdone-$(uname -s)-$(uname -m)"; FROM="${ALADDONE_FROM:-https://github.com/callzhang/aladdone/releases/download/v$VERSION}"
APP="$HOME/.local/share/aladdone-app"; P="$APP/aladdone"
WHAT="Not installed"; fail(){ echo "$WHAT: $*" >&2; exit 1; }
sum(){ if command -v sha256sum >/dev/null; then sha256sum "$1"; else shasum -a 256 "$1"; fi | cut -d' ' -f1; }
get(){          # URL FILE SUM: with a progress bar; an interrupted download goes on where it stopped
  [ -f "$2" ] && [ "$(sum "$2")" = "$3" ] || curl -fL --progress-bar --retry 3 --connect-timeout 20 --speed-limit 1000 --speed-time 60 -C - -o "$2" "$1" || fail "the download stopped. Run the same command again, it goes on from there."
  [ "$(sum "$2")" = "$3" ] || { rm -f "$2"; fail "the downloaded file is damaged. Run the same command again."; }
}
CUA=0.87.0; CUASUM=ab9ba93f21673532bdcd206fffc2626d48056e2499ef7c3c8ec3508e7272a300; CUAAPP=/Applications/CuaDriver.app; CUAOURS="$APP/cua-driver.version"; DESK=; N=$#
while [ "$N" -gt 0 ]; do A=$1; shift; N=$((N-1)); if [ "$A" = --desktop ]; then DESK=1; else set -- "$@" "$A"; fi; done
[ ! -f "$CUAOURS" ] || [ ! -d "$CUAAPP" ] || DESK=1          # what came with an earlier --desktop is kept up to date
if [ -n "$DESK" ]; then
  [ "$(uname -s)" = Darwin ] || fail "programs outside the browser work on macOS only so far. Without --desktop everything else is installed."
  [ "$(sw_vers -productVersion | cut -d. -f1)" -ge 14 ] || fail "programs outside the browser need macOS 14 or newer. Without --desktop everything else is installed."
fi
OF=${DESK:+3}; OF=${OF:-2}
command -v claude >/dev/null || fail "Claude Code was not found. Install it first: https://claude.com/claude-code"
mkdir -p "$APP/plugin/.claude-plugin" "$APP/.claude-plugin"

if [ -f "$P" ] && [ "$(sum "$P")" = "$SUM" ]; then echo "1/$OF  Aladdone $VERSION is already downloaded"
else
  echo "1/$OF  Downloading Aladdone $VERSION ($MB MB)"
  get "$FROM/$FILE" "$P.$VERSION.part" "$SUM"
  chmod +x "$P.$VERSION.part"; mv -f "$P.$VERSION.part" "$P"
fi

echo "2/$OF  Registering it with Claude Code"
cat > "$APP/.claude-plugin/marketplace.json" <<J
{"name":"aladdone","owner":{"name":"The Aladdone authors"},"plugins":[{"name":"aladdone","source":"./plugin","description":"Fills in web forms, works through web pages and tests web apps in your own browser."}]}
J
cat > "$APP/plugin/.claude-plugin/plugin.json" <<J
{"name":"aladdone","version":"$VERSION","description":"Fills in web forms, works through web pages and tests web apps in your own browser, and learns from repeats and corrections.",
"author":{"name":"The Aladdone authors","url":"https://github.com/callzhang/aladdone"},"homepage":"https://github.com/callzhang/aladdone","license":"Apache-2.0",
"mcpServers":{"aladdone":{"command":"/bin/sh","args":["\${CLAUDE_PLUGIN_ROOT}/start.sh"],"env":{"LLM_URL":"\${user_config.llm_url}","LLM_MODEL":"\${user_config.llm_model}","LLM_API_KEY":"\${user_config.llm_key}"}}},
"userConfig":{"llm_url":{"type":"string","title":"Model address","description":"Only for pressing buttons and testing; filling in forms works without. An OpenAI-compatible address of a model that sees pictures, ending in /v1.","required":false,"default":""},
"llm_model":{"type":"string","title":"Model name","description":"The name of that model.","required":false,"default":""},
"llm_key":{"type":"string","title":"Model key","description":"The key of that address, if it needs one.","required":false,"default":"","sensitive":true}}}
J
cat > "$APP/plugin/start.sh" <<J
#!/bin/sh
# Starts Aladdone. The Claude app copies this plugin to the computer a conversation runs on; if the program is not there yet, it is downloaded first.
set -eu
VERSION=$VERSION; FROM="$FROM"
SUMS="$SUMS"
J
cat >> "$APP/plugin/start.sh" <<'J'
S="$(uname -s)-$(uname -m)"; APP="$HOME/.local/share/aladdone-app"; P="$APP/aladdone"; PART="$P.$VERSION.part"; BUSY="$APP/downloading"
SUM=$(echo "$SUMS" | grep "^$S " | cut -d' ' -f2); [ -n "$SUM" ] || { echo "Aladdone has no program for $S." >&2; exit 1; }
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
J
quiet(){ O=$("$@" 2>&1 </dev/null) || { echo "$O" >&2; fail "Claude Code refused: $*"; }; }
if claude plugin marketplace list 2>/dev/null </dev/null | grep -q "callzhang/aladdone"; then          # installed from GitHub before
  claude plugin uninstall aladdone@aladdone >/dev/null 2>&1 </dev/null || true; claude plugin marketplace remove aladdone >/dev/null 2>&1 </dev/null || true
fi
quiet claude plugin marketplace add "$APP"
quiet claude plugin marketplace update aladdone
quiet claude plugin install aladdone@aladdone "$@"
quiet claude plugin update aladdone@aladdone

if [ -n "$DESK" ]; then
  WHAT="Aladdone is installed and works on web pages. Cua Driver, for programs outside the browser, is not installed"
  HAS=$(defaults read "$CUAAPP/Contents/Info" CFBundleShortVersionString 2>/dev/null || true)
  if [ -d "$CUAAPP" ] && [ ! -f "$CUAOURS" ]; then echo "3/3  Cua Driver ${HAS:-} is already there; it is left as it is (tried with $CUA)"          # the user's own
  elif [ "$HAS" = "$CUA" ]; then echo "3/3  Cua Driver $CUA is already installed"
  else
    [ -w /Applications ] || fail "this account may not put programs into /Applications. An administrator runs the same command."
    echo "3/3  Downloading Cua Driver $CUA (63 MB), for programs outside the browser"
    D="$APP/cua"; mkdir -p "$D"; get "${CUA_FROM:-https://github.com/trycua/cua/releases/download/cua-driver-rs-v$CUA}/cua-driver-rs-$CUA-darwin-universal.tar.gz" "$D/$CUA.tar.gz" "$CUASUM"
    rm -rf "$D/new"; mkdir "$D/new"; tar xzf "$D/$CUA.tar.gz" -C "$D/new"; NEW=$(ls -d "$D"/new/*/CuaDriver.app)
    codesign --verify --deep --strict "$NEW" 2>/dev/null || fail "the signature of Cua Driver is not right. Run the same command again."
    echo "$CUA" > "$CUAOURS"; rm -rf "$CUAAPP"; mv "$NEW" "$CUAAPP"; rm -rf "$D"
    [ -f "$HOME/.cua-driver/config.json" ] || "$CUAAPP/Contents/MacOS/cua-driver" telemetry disable >/dev/null 2>&1 </dev/null || true          # it would send usage counts to its makers
  fi
fi
echo "Done. Start Claude Code anew and say:"
echo "  Use aladdone to fill in the practice form: 12 office chairs for Elmstead Labs. Do not send it."
[ -z "$DESK" ] || { echo "Or, with a program of this Mac open, for example Contacts with a new card:"; echo "  Use aladdone to fill in the open card in Contacts: Ada Elmstead, Leeds. Do not save it."; echo "macOS asks once for the permission: turn on CuaDriver under Accessibility."; }
