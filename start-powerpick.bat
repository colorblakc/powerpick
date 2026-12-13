@echo off
setlocal EnableExtensions
title PowerPick - Local Server
for /f %%E in ('echo prompt $E ^| cmd') do set "ESC=%%E"
set "RESET=%ESC%[0m"
set "PURPLE=%ESC%[95m"
set "MINT=%ESC%[96m"
set "DIM=%ESC%[90m"
set "GOOD=%ESC%[30;102m"
set "INFO=%ESC%[30;106m"
set "FAIL=%ESC%[97;101m"
cls
echo.
echo   %PURPLE%=====================================================%RESET%
echo   %PURPLE%                  P O W E R P I C K                  %RESET%
echo   %PURPLE%=====================================================%RESET%
echo.
echo   %INFO% LOCAL SERVER %RESET%  %DIM%Your electrical supplies store%RESET%
echo.

cd /d "K:\powerpick\powerpick" 2>nul
if errorlevel 1 (
    echo   %FAIL% ERROR %RESET% Project folder not found.
    echo   Check that K:\powerpick\powerpick exists.
    goto :error
)
if not exist "manage.py" (
    echo   %FAIL% ERROR %RESET% manage.py was not found in the project folder.
    goto :error
)
if not exist ".venv\Scripts\activate.bat" (
    echo   %FAIL% ERROR %RESET% The Python virtual environment was not found.
    echo   Create it first with: py -m venv .venv
    goto :error
)
call ".venv\Scripts\activate.bat"
if errorlevel 1 (
    echo   %FAIL% ERROR %RESET% Could not activate the virtual environment.
    goto :error
)

echo   %GOOD% READY %RESET%  Virtual environment activated
echo   %INFO% SHOP  %RESET%  %MINT%http://127.0.0.1:8000/%RESET%
echo   %INFO% STAFF %RESET%  %MINT%http://127.0.0.1:8000/staff/%RESET%
echo.
echo   Opening the shop in your browser...
echo   %DIM%Keep this window open. Press Ctrl+C to stop the server.%RESET%
echo.
echo   %PURPLE%-----------------------------------------------------%RESET%
echo.
start "" cmd /c "timeout /t 3 /nobreak >nul & start "" http://127.0.0.1:8000/"
python manage.py runserver 127.0.0.1:8000
echo.
echo   %INFO% STOPPED %RESET%  The server has stopped.
pause
exit /b

:error
echo.
pause
exit /b 1
