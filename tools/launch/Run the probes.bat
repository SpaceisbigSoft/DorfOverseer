@echo off
rem DF AI Overseer: the read-only questions to copies of forts A and B (tools\probe_copies.py; docs\probes.md).
rem Stays in its folder (tools\launch of the clone); a copy of it in Documents finds the clone too.
rem "Run the probes.bat" --check   only looks what is in the way
title DF AI Overseer: the probes
setlocal
set "TOOL=%~dp0..\probe_copies.py"
if not exist "%TOOL%" set "TOOL=%USERPROFILE%\Documents\Claude Project Creation Logs\Dorf AI Overseer\Work\DorfOverseer\tools\probe_copies.py"
if not exist "%TOOL%" echo Not found: "%TOOL%"
if not exist "%TOOL%" echo The clone DorfOverseer in the log folder's Work must be there and up to date.
if not exist "%TOOL%" pause
if not exist "%TOOL%" exit /b 3
echo.
echo  This asks copies of forts A and B some questions. Your forts are not played.
echo.
echo  - The newest save of fort A is copied. Its game opens, loads the copy and stays paused.
echo  - Six questions are asked. Then half a game day passes, and two are asked again.
echo  - The game closes without saving and the copy is deleted. Then the same for fort B.
echo.
echo  It takes about 10 to 40 minutes in all (a guess: nobody has timed it yet).
echo  Please leave the game's window alone until it closes by itself.
echo  To stop early: press Ctrl+C once and wait. If Windows asks to end the batch job, answer N.
echo.
python -u "%TOOL%" %*
set "CODE=%ERRORLEVEL%"
echo.
if "%CODE%"=="0" echo  All went well. After a run the answers are in the folder named above: open summary.md.
if "%CODE%"=="1" echo  Not everything went well. The lines above and summary.md say what.
if "%CODE%"=="2" echo  Look at the lines above: something is in the way, or it was only a check. Nothing was started.
if "%CODE%"=="3" echo  It could not start. The line above says why.
echo.
pause
exit /b %CODE%
