# Adds (or replaces) the Creo Keys mapkey block (ck) in config.pro. Keeps a dated backup first.
# Usage: powershell -ExecutionPolicy Bypass -File tools\install_mapkey.ps1 -ConfigPro "<the config.pro Creo loads at start-up>"
param([Parameter(Mandatory = $true)][string]$ConfigPro)
$ErrorActionPreference = "Stop"
$block = Get-Content -Raw (Join-Path $PSScriptRoot "..\creo_keys_mapkey.pro")
$text = if (Test-Path $ConfigPro) { Get-Content -Raw $ConfigPro } else { "" }
Copy-Item $ConfigPro ($ConfigPro + ".bak_creokeys_" + (Get-Date -Format yyyyMMdd_HHmmss)) -ErrorAction SilentlyContinue
$pattern = '(?s)! >>>>> CREO-KEYS-MAPKEYS BEGIN.*?! <<<<< CREO-KEYS-MAPKEYS END <<<<<\r?\n?'
if ($text -match $pattern) { $text = [regex]::Replace($text, $pattern, $block) }
else { if ($text -and -not $text.EndsWith("`n")) { $text += "`r`n" }; $text += $block }
[IO.File]::WriteAllText($ConfigPro, $text, [Text.Encoding]::ASCII)
Write-Host "Creo Keys mapkey 'ck' is in $ConfigPro. Restart Creo (or load config.pro) to use it."
