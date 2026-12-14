# Builds dist\CreoKeys\CreoKeys.exe (one folder, no Python needed on the PC that runs it).
# Builds in %TEMP% first: cloud-sync tools can lock files in a synced folder while PyInstaller rewrites them.
$ErrorActionPreference = "Stop"
$root = Split-Path $PSScriptRoot -Parent
$work = Join-Path $env:TEMP "creokeys_build"
$tmpDist = Join-Path $work "dist"
Set-Location $root
py -3 -m PyInstaller --noconfirm --clean --name CreoKeys --console `
  --add-data "$root\creokeys\web;creokeys\web" `
  --workpath $work --specpath $work --distpath $tmpDist (Join-Path $root "run_creokeys.py")
if (-not (Test-Path (Join-Path $tmpDist "CreoKeys\_internal\creokeys\web\creo.html"))) { throw "Build is missing the web page" }
Copy-Item (Join-Path $root "creo_keys_mapkey.pro") (Join-Path $tmpDist "CreoKeys") -Force
$out = Join-Path $root "dist\CreoKeys"
New-Item -ItemType Directory -Force $out | Out-Null
robocopy (Join-Path $tmpDist "CreoKeys") $out /MIR /XF keys.json /R:3 /W:2 /NFL /NDL /NJH /NJS | Out-Null
if ($LASTEXITCODE -ge 8) { throw "Copy to $out failed (robocopy $LASTEXITCODE)" }
if (-not (Test-Path (Join-Path $out "keys.json"))) { Copy-Item (Join-Path $root "keys.json") $out }  # keep an edited layout
Write-Host "Built: $out\CreoKeys.exe"
