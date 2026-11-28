@echo off
rem Start the keepers that aren't running and exit (no window loop): start-keepers.ps1 -StartOnly.
rem For Claude Helper's Control Room. The keepers' window is "Start keepers.bat".
powershell -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%~dp0start-keepers.ps1" -StartOnly
exit /b %ERRORLEVEL%
