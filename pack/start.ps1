# Starts Aladdone on Windows; if the program is not there yet, it is downloaded and checked first. The same as start.sh does on macOS and Linux.
$ErrorActionPreference='Stop'; $ProgressPreference='SilentlyContinue'
$version=(Get-Content "$PSScriptRoot\VERSION" -Raw).Trim(); $s='Windows-AMD64'
$from=if($env:ALADDONE_FROM){$env:ALADDONE_FROM}else{"https://github.com/callzhang/aladdone/releases/download/v$version"}
$app="$env:LOCALAPPDATA\Aladdone"; $p="$app\aladdone.exe"; $part="$app\aladdone.$version.part"
$sum=((Get-Content "$PSScriptRoot\programs.txt") -match "^$s ")[0].Split(' ')[1]
function Right($f){ (Test-Path $f) -and ((Get-FileHash $f -Algorithm SHA256).Hash -eq $sum) }
if(-not (Right $p)){
  [Console]::Error.WriteLine("Downloading Aladdone $version for this computer"); New-Item -ItemType Directory -Force $app | Out-Null
  $one=New-Object Threading.Mutex($false,'Local\AladdoneDownload'); try{ $one.WaitOne() | Out-Null }catch [Threading.AbandonedMutexException]{}
  try{
    if(-not (Right $p)){
      if(-not (Right $part)){ & "$env:SystemRoot\System32\curl.exe" -fsSL --retry 3 --connect-timeout 20 -C - -o $part "$from/aladdone-$s.exe" }
      if(Right $part){ if(Test-Path $p){ Move-Item -Force $p "$p.$(Get-Random).old" }; Move-Item -Force $part $p } elseif($LASTEXITCODE -eq 0){ Remove-Item -Force $part }
    }
  } finally { $one.ReleaseMutex() }
  if(-not (Right $p)){ [Console]::Error.WriteLine('The download of Aladdone did not work; it goes on the next time.'); exit 1 }
}
Get-ChildItem "$app\*.old" -ErrorAction SilentlyContinue | Remove-Item -Force -ErrorAction SilentlyContinue          # versions that were still running when they were replaced
& $p @args; exit $LASTEXITCODE
