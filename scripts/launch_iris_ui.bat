@echo off
REM IRIS AI Assistant - Launch with UI
REM ===================================
REM This script launches IRIS with the graphical user interface

REM Get the directory where this script is located
set SCRIPT_DIR=%~dp0

REM Change to the project root directory
cd /d "%SCRIPT_DIR%.."

REM Activate virtual environment if it exists
if exist ".venv\Scripts\activate.bat" (
    echo Activating virtual environment...
    call .venv\Scripts\activate.bat
)

REM Launch IRIS with UI
echo Starting IRIS AI Assistant...
python run.py

REM Keep window open if there's an error
if errorlevel 1 (
    echo.
    echo IRIS encountered an error. Press any key to exit...
    pause >nul
)
