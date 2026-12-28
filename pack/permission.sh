#!/bin/bash
# macOS only, for a test machine: Chrome is the default browser with its ordinary user data; the switch is turned on and the question answered by script, like a person would.
# usage: permission.sh COMMAND [ARGUMENT ...]      pictures go to ./shots
set -u; mkdir -p shots; D="$HOME/Library/Application Support/Google/Chrome"; P="$HOME/Library/Preferences/com.apple.LaunchServices/com.apple.launchservices.secure"
defaults write "$P" LSHandlers -array-add '{LSHandlerURLScheme=https;LSHandlerRoleAll="com.google.chrome";}'; sleep 1
echo "== before Chrome allows it"; python pack/check.py "$@" 2>&1 | grep -E "^look|NoBrowser|error" | head -3 | cut -c1-400      # DEFAULT=1 is set by the caller
open -a "Google Chrome" --args --no-first-run --no-default-browser-check --use-mock-keychain; sleep 6; screencapture -x shots/1.png
open -a "Google Chrome" "chrome://inspect/#remote-debugging"; sleep 4; screencapture -x shots/2-opened-with-open.png
osascript -e 'tell application "Google Chrome" to get URL of active tab of front window' || true
osascript -e 'tell application "Google Chrome" to set URL of active tab of front window to "chrome://inspect/#remote-debugging"' || true; sleep 4; screencapture -x shots/3-page.png
cat > look.applescript <<'A'
on run argv
 set want to item 1 of argv
 tell application "System Events" to tell process "Google Chrome"
  set frontmost to true
  repeat 60 times
   repeat with w in windows
    repeat with e in (entire contents of w)
     try
      if (class of e is button or class of e is checkbox) and ((title of e as text) starts with want or (description of e as text) starts with want or (name of e as text) starts with want) then
       click e
       return "clicked " & want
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
osascript -e 'tell application "System Events" to tell process "Google Chrome" to set value of attribute "AXManualAccessibility" to true' 2>&1 | head -1
osascript look.applescript "Allow remote debugging" & W=$!; for i in $(seq 50); do kill -0 $W 2>/dev/null || break; sleep 1; done; kill $W 2>/dev/null; sleep 1
screencapture -x shots/4-switch.png; ls "$D/DevToolsActivePort" || { echo "the switch was not turned on by script; turned on in the settings file"; osascript -e 'quit app "Google Chrome"'; sleep 4
 python - "$D/Local State" <<'Y'
import json,sys; p=sys.argv[1]; d=json.load(open(p)); d.setdefault("devtools",{}).setdefault("remote_debugging",{})["user-enabled"]=True; json.dump(d,open(p,"w"))
Y
 open -a "Google Chrome" --args --no-first-run --no-default-browser-check --use-mock-keychain; sleep 6; }
ls "$D/DevToolsActivePort"
(sleep 6; screencapture -x shots/5-question.png; osascript look.applescript "Allow"; sleep 1; screencapture -x shots/6-after.png) &
echo "== with the question"; timeout 100 python pack/check.py "$@" 2>&1 | grep -v "INFO\|Request" | cut -c1-500 | tail -8; R=${PIPESTATUS[0]}; screencapture -x shots/7-end.png; wait; exit $R
