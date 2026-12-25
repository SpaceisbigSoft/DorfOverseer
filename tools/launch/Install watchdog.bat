@echo off
rem Registers the keepers' watchdog in Task Scheduler (install-watchdog-task.ps1). To take it out: "Install watchdog.bat" -Remove
powershell -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%~dp0install-watchdog-task.ps1" %*
pause
