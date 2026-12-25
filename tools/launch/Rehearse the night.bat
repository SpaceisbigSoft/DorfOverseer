@echo off
rem DF AI Overseer: a rehearsal of the night (tools\night_rehearsal.py; docs\night-queue.md).
rem Stays in its folder (tools\launch of the clone); a copy of it in Documents finds the clone too.
rem "Rehearse the night.bat" --check   only looks what is in the way
title DF AI Overseer: the night's rehearsal
setlocal
set "TOOL=%~dp0..\night_rehearsal.py"
if not exist "%TOOL%" set "TOOL=%USERPROFILE%\Documents\Claude Project Creation Logs\Dorf AI Overseer\Work\DorfOverseer\tools\night_rehearsal.py"
if not exist "%TOOL%" echo Not found: "%TOOL%"
if not exist "%TOOL%" echo The clone DorfOverseer in the log folder's Work must be there and up to date.
if not exist "%TOOL%" pause
if not exist "%TOOL%" exit /b 3
echo.
echo  This rehearses a night, in about an hour. Your forts are not played.
echo.
echo  - It looks first. If something is in the way, it says what to close, and stops.
echo  - Then the test game opens (a copy of fort B). Some dangers come one after another.
echo  - Then a fort plays on by itself, is saved, and the game closes.
echo  - At the end a page opens that says in plain words how it went.
echo.
echo  Please leave the game's window alone. You can go to bed.
echo  To stop early: press Ctrl+C once and wait. If Windows asks to end the batch job, answer N.
echo  Stopped, or the PC went down: double-click this file again. It goes on where it was.
echo.
python -u "%TOOL%" %*
set "CODE=%ERRORLEVEL%"
echo.
if "%CODE%"=="0" echo  All of it went well. Write "rehearsal done" to Claude.
if "%CODE%"=="1" echo  Something went wrong in it. Write "rehearsal done" to Claude.
if "%CODE%"=="2" echo  Not finished. Double-click this file again to go on.
if "%CODE%"=="3" echo  Nothing was played. The lines above say why.
if "%CODE%"=="4" echo  Only looked. Nothing was started.
echo.
pause
exit /b %CODE%
