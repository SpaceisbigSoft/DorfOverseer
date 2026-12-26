@echo off
rem DF AI Overseer: a night of tests on copies of one save (tools\night_slots.py, tools\night_queue.py; docs\night-queue.md).
rem Stays in its folder (tools\launch of the clone).  "Start a night of tests.bat" check   only looks
title DF AI Overseer: a night of tests
setlocal
set "TOOLS=%~dp0.."
set "PLAN=%TOOLS%\..\docs\night-plan-0117.json"
if not exist "%PLAN%" echo Not found: "%PLAN%"
if not exist "%PLAN%" pause
if not exist "%PLAN%" exit /b 3
if /i "%~1"=="check" goto look
echo.
echo  Four games play copies of fort B until 07:30. Your forts are not played.
echo  Close every Dwarf Fortress, keeper and test first. To stop early: Ctrl+C once, then wait.
echo.
python -u "%TOOLS%\night_slots.py" "%PLAN%"
if errorlevel 1 goto end
python -u "%TOOLS%\night_queue.py" run "%PLAN%"
goto end
:look
python -u "%TOOLS%\night_slots.py" --look "%PLAN%"
if errorlevel 1 goto end
python -u "%TOOLS%\night_queue.py" check "%PLAN%"
:end
echo.
pause
