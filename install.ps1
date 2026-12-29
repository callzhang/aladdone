# Installs Aladdone for Claude Code on Windows: downloads the program and registers it as a plugin. Run it again to update or repair.
#   irm https://github.com/callzhang/aladdone/releases/latest/download/install.ps1 | iex
#   ... with a model:  $env:ALADDONE_CONFIG='llm_url=http://my-server:8000/v1 llm_model=my-model'; irm ... | iex
# Everything goes to %LOCALAPPDATA%\Aladdone.
& {
$ErrorActionPreference='Stop'
$version='0.2.0'
$sum='0'
$mb=0
$start='ac7989055d55e88b5fb0d6a81ee7e0582e0bc99d1f9227692301eb3114e19b7c'
function Fail($m){ Write-Host "Not installed: $m" -ForegroundColor Red; throw "Aladdone was not installed." }
if($env:PROCESSOR_ARCHITECTURE -notin 'AMD64','ARM64'){ Fail "Aladdone has no program for $env:PROCESSOR_ARCHITECTURE." }          # on ARM, Windows 11 runs the program for Intel and AMD
if(-not (Get-Command claude -ErrorAction SilentlyContinue)){ Fail 'Claude Code was not found. Install it first: https://claude.com/claude-code' }
$from=if($env:ALADDONE_FROM){$env:ALADDONE_FROM}else{"https://github.com/callzhang/aladdone/releases/download/v$version"}
$app="$env:LOCALAPPDATA\Aladdone"; $p="$app\aladdone.exe"; New-Item -ItemType Directory -Force "$app\plugin\.claude-plugin","$app\.claude-plugin" | Out-Null
function Right($f,$s){ (Test-Path $f) -and ((Get-FileHash $f -Algorithm SHA256).Hash -eq $s) }
function Get-It($url,$f,$s,$how){          # an interrupted download goes on where it stopped
  if(-not (Right $f $s)){ & "$env:SystemRoot\System32\curl.exe" -fL $how --retry 3 --connect-timeout 20 --speed-limit 1000 --speed-time 60 -C - -o $f $url; if($LASTEXITCODE){ Fail 'the download stopped. Run the same command again, it goes on from there.' } }
  if(-not (Right $f $s)){ Remove-Item -Force $f; Fail 'the downloaded file is damaged. Run the same command again.' }
}
if(Right $p $sum){ Write-Host "1/2  Aladdone $version is already downloaded" }
else{
  Write-Host "1/2  Downloading Aladdone $version ($mb MB)"; $part="$app\aladdone.$version.part"
  Get-It "$from/aladdone-Windows-AMD64.exe" $part $sum '--progress-bar'
  if(Test-Path $p){ Move-Item -Force $p "$p.$(Get-Random).old" }; Move-Item -Force $part $p          # one that is running can be renamed, not replaced
}
Write-Host '2/2  Registering it with Claude Code'
$utf8=New-Object Text.UTF8Encoding($false)
[IO.File]::WriteAllText("$app\.claude-plugin\marketplace.json",'{"name":"aladdone","owner":{"name":"The Aladdone authors"},"plugins":[{"name":"aladdone","source":"./plugin","description":"Fills in web forms, works through web pages and tests web apps in your own browser."}]}',$utf8)
[IO.File]::WriteAllText("$app\plugin\.claude-plugin\plugin.json",'{"name":"aladdone","version":"'+$version+'","description":"Fills in web forms, works through web pages and tests web apps in your own browser, and learns from repeats and corrections.","author":{"name":"The Aladdone authors","url":"https://github.com/callzhang/aladdone"},"homepage":"https://github.com/callzhang/aladdone","license":"Apache-2.0","mcpServers":"./aladdone.mcpb"}',$utf8)
$b="$app\plugin\aladdone.mcpb"; if(-not (Right $b $start)){ Get-It "$from/aladdone.mcpb" "$app\aladdone.$start.part" $start '-s'; Move-Item -Force "$app\aladdone.$start.part" $b }
function Claude-Says{ $ErrorActionPreference='Continue'; & claude @args 2>&1 | Out-String }
function Claude-It{ $o=Claude-Says @args; if($LASTEXITCODE){ Write-Host $o; Fail "Claude Code refused: claude $args" } }
$config=@(); foreach($c in ("$env:ALADDONE_CONFIG" -split '\s+' | Where-Object { $_ })){ $config+='--config',$c }
if((Claude-Says plugin marketplace list) -match 'callzhang/aladdone'){ Claude-Says plugin uninstall aladdone@aladdone | Out-Null; Claude-Says plugin marketplace remove aladdone | Out-Null }          # installed from GitHub before
Claude-It plugin marketplace add $app
Claude-It plugin marketplace update aladdone
Claude-It plugin install aladdone@aladdone @config
Claude-It plugin update aladdone@aladdone
Write-Host 'Done. Start Claude Code anew and say:'
Write-Host '  Use aladdone to fill in the practice form: 12 office chairs for Elmstead Labs. Do not send it.'
}
