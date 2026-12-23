@echo off
rem Start fort A's keeper alone (start-one-keeper.ps1 -Fort A; the preset in DF-AI\logs\aa-preset.txt, else War-hold).
rem The six at once: "Start keepers.bat".
powershell -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%~dp0start-one-keeper.ps1" -Fort A
if errorlevel 1 (pause) else (timeout /t 5 >nul)
