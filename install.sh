#!/bin/sh
# Installs Aladdone for Claude Code: downloads the program for this computer, with a progress bar, and registers it as a plugin.
#   curl -fsSL https://github.com/callzhang/aladdone/releases/latest/download/install.sh | sh
#   ... | sh -s -- --config llm_url=http://my-server:8000/v1 --config llm_model=my-model
# Everything goes to ~/.local/share/aladdone-app. Run it again to update or repair.
set -eu
VERSION=0.1.0
case "$(uname -s)-$(uname -m)" in          # with each release: the SHA-256 of its programs
 Darwin-arm64) SUM=c454ec298e5fbefb8a2a0e378ff407bc6eebd242c3c962a6b2cb8099d10c5b2a; MB=25;;
 Darwin-x86_64) SUM=b9ab15694c26ac0cfc7b6e7e7bf15d6f84c5bd3018819de8dfa198a1387e545d; MB=27;;
 Linux-x86_64) SUM=b22d7a9a514a7d0817574283a6503aa7fe5635f148a89e6e496722ae2aa14981; MB=53;;
 *) echo "Aladdone has no program for $(uname -s) $(uname -m)." >&2; exit 1;;
esac
FILE="aladdone-$(uname -s)-$(uname -m)"; FROM="${ALADDONE_FROM:-https://github.com/callzhang/aladdone/releases/download/v$VERSION}"
APP="$HOME/.local/share/aladdone-app"; P="$APP/aladdone"
fail(){ echo "Not installed: $*" >&2; exit 1; }
sum(){ if command -v sha256sum >/dev/null; then sha256sum "$1"; else shasum -a 256 "$1"; fi | cut -d' ' -f1; }
command -v claude >/dev/null || fail "Claude Code was not found. Install it first: https://claude.com/claude-code"
mkdir -p "$APP/plugin/.claude-plugin" "$APP/.claude-plugin"

if [ -f "$P" ] && [ "$(sum "$P")" = "$SUM" ]; then echo "1/2  Aladdone $VERSION is already downloaded"
else
  echo "1/2  Downloading Aladdone $VERSION ($MB MB)"          # an interrupted download goes on where it stopped
  [ -f "$P.$VERSION.part" ] && [ "$(sum "$P.$VERSION.part")" = "$SUM" ] || curl -fL --progress-bar --retry 3 --connect-timeout 20 --speed-limit 1000 --speed-time 60 -C - -o "$P.$VERSION.part" "$FROM/$FILE" || fail "the download stopped. Run the same command again, it goes on from there."
  [ "$(sum "$P.$VERSION.part")" = "$SUM" ] || { rm -f "$P.$VERSION.part"; fail "the downloaded file is damaged. Run the same command again."; }
  chmod +x "$P.$VERSION.part"; mv -f "$P.$VERSION.part" "$P"
fi

echo "2/2  Registering it with Claude Code"
cat > "$APP/.claude-plugin/marketplace.json" <<J
{"name":"aladdone","owner":{"name":"The Aladdone authors"},"plugins":[{"name":"aladdone","source":"./plugin","description":"Fills in web forms, works through web pages and tests web apps in your own browser."}]}
J
cat > "$APP/plugin/.claude-plugin/plugin.json" <<J
{"name":"aladdone","version":"$VERSION","description":"Fills in web forms, works through web pages and tests web apps in your own browser, and learns from repeats and corrections.",
"author":{"name":"The Aladdone authors","url":"https://github.com/callzhang/aladdone"},"homepage":"https://github.com/callzhang/aladdone","license":"Apache-2.0",
"mcpServers":{"aladdone":{"command":"$P","args":[],"env":{"LLM_URL":"\${user_config.llm_url}","LLM_MODEL":"\${user_config.llm_model}","LLM_API_KEY":"\${user_config.llm_key}"}}},
"userConfig":{"llm_url":{"type":"string","title":"Model address","description":"Only for pressing buttons and testing; filling in forms works without. An OpenAI-compatible address of a model that sees pictures, ending in /v1.","required":false,"default":""},
"llm_model":{"type":"string","title":"Model name","description":"The name of that model.","required":false,"default":""},
"llm_key":{"type":"string","title":"Model key","description":"The key of that address, if it needs one.","required":false,"default":"","sensitive":true}}}
J
quiet(){ O=$("$@" 2>&1 </dev/null) || { echo "$O" >&2; fail "Claude Code refused: $*"; }; }
if claude plugin marketplace list 2>/dev/null </dev/null | grep -q "callzhang/aladdone"; then          # installed from GitHub before
  claude plugin uninstall aladdone@aladdone >/dev/null 2>&1 </dev/null || true; claude plugin marketplace remove aladdone >/dev/null 2>&1 </dev/null || true
fi
quiet claude plugin marketplace add "$APP"
quiet claude plugin marketplace update aladdone
quiet claude plugin install aladdone@aladdone "$@"
quiet claude plugin update aladdone@aladdone
echo "Done. Start Claude Code anew and say:"
echo "  Use aladdone to fill in the practice form: 12 office chairs for Elmstead Labs. Do not send it."
