@echo off
rem Start fort D's keeper alone (start-one-keeper.ps1 -Fort D; the preset its keeper last ran with).
rem The six at once: "Start keepers.bat".
powershell -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%~dp0start-one-keeper.ps1" -Fort D
if errorlevel 1 (pause) else (timeout /t 5 >nul)
