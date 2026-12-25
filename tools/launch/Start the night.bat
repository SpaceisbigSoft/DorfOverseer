@echo off
rem The night queue: double-click in the evening (start-night.ps1; the plan: night-plan.json beside this file).
powershell -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%~dp0start-night.ps1" %*
pause
