@echo off
rem Starts the Creo Keys helper. Leave this window open (minimise it). Then run mapkey ck in Creo.
rem Uses dist\CreoKeys\CreoKeys.exe (no Python needed). Falls back to Python if the exe is missing.
title Creo Keys
cd /d "%~dp0"
if exist "dist\CreoKeys\CreoKeys.exe" (
  "dist\CreoKeys\CreoKeys.exe" --layout "%~dp0keys.json" %*
) else (
  where py >nul 2>nul && (py -3 -m creokeys %*) || (python -m creokeys %*)
)
pause
