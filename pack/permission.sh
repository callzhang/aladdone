#!/bin/bash
# macOS only, for a test machine: Chrome is the default browser with its ordinary user data; the switch is turned on and the question answered by script, like a person would.
# usage: DEFAULT=1 permission.sh COMMAND [ARGUMENT ...]      pictures go to ./shots
set -u; mkdir -p shots; D="$HOME/Library/Application Support/Google/Chrome"; P="$HOME/Library/Preferences/com.apple.LaunchServices/com.apple.launchservices.secure"
t(){ perl -e 'alarm shift; exec @ARGV or exit 127' "$@"; }          # a time limit for every step: some wait for a question that nobody sees
shot(){ t 8 screencapture -x "shots/$1.png" || echo "no picture $1"; }
say(){ echo "$(date +%T) $*"; }
start(){ "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" --no-first-run --no-default-browser-check --use-mock-keychain >/dev/null 2>&1 & sleep 8; }
defaults write "$P" LSHandlers -array-add '{LSHandlerURLScheme=https;LSHandlerRoleAll="com.google.chrome";}'; sleep 1
say "Chrome starts"; start
say "before Chrome allows it"; t 60 python pack/check.py "$@" 2>&1 | grep -E "^look" | cut -c1-420; sleep 3; shot 1
cat > click.applescript <<'A'
on run argv
 set want to item 1 of argv
 tell application "System Events" to tell process "Google Chrome"
  repeat 30 times
   repeat with w in windows
    set all to {}
    try
     set all to entire contents of w
    end try
    repeat with e in all
     try
      set n to ""
      if role of e is in {"AXButton", "AXCheckBox"} then
       try
        set n to n & (name of e as text)
       end try
       try
        set n to n & "|" & (description of e as text)
       end try
       if n starts with want or n contains ("|" & want) then
        click e
        return "clicked: " & n
       end if
      end if
     end try
    end repeat
   end repeat
   delay 0.5
  end repeat
 end tell
 return "not found: " & want
end run
A
say "switch: $(t 40 osascript click.applescript "Allow remote debugging" 2>&1)"; sleep 1; shot 4
if [ ! -f "$D/DevToolsActivePort" ]; then
 say "not turned on by a click; turned on in the settings file"; t 10 osascript -e 'quit app "Google Chrome"' || pkill -x "Google Chrome"; sleep 5
 python - "$D/Local State" <<'Y'
import json,sys; p=sys.argv[1]; d=json.load(open(p)); d.setdefault("devtools",{}).setdefault("remote_debugging",{})["user-enabled"]=True; json.dump(d,open(p,"w"))
Y
 start; fi
ls -la "$D/DevToolsActivePort"
(sleep 8; shot 5; say "question: $(t 50 osascript click.applescript "Allow" 2>&1)"; sleep 1; shot 6) & W=$!
say "with the question"; t 110 python pack/check.py "$@" > check.log 2>&1; R=$?; grep -v "INFO\|Request" check.log | cut -c1-400 | tail -8; shot 7; wait $W; pkill -x "Google Chrome"; say "end $R"; exit $R
