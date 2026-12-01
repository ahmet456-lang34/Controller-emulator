
@echo off
title PadForge - Windows Installer
color 0B
setlocal

echo ==========================================
echo          PADFORGE WINDOWS SETUP
echo ==========================================
echo.

where py >nul 2>&1
if errorlevel 1 (
    echo Python not found. Installing Python...
    winget install -e --id Python.Python.3.12 --accept-package-agreements --accept-source-agreements
    echo.
)

where py >nul 2>&1
if errorlevel 1 (
    echo Python installation failed.
    echo Install Python manually from https://python.org
    pause
    exit /b 1
)

echo Installing required libraries...
py -m pip install --upgrade pip
py -m pip install PyQt6 vgamepad pynput

if errorlevel 1 (
    echo.
    echo Library installation failed!
    pause
    exit /b 1
)

echo.
echo ==========================================
echo Installation completed!
echo ==========================================
echo.

if not exist "%~dp0padforge_windows.py" (
    echo padforge_windows.py not found!
    pause
    exit /b 1
)

echo Starting PadForge...
start "" py "%~dp0padforge_windows.py"

echo.
echo ==========================================
echo Thank you for using this Python script!
echo Thanks from IDC
echo ==========================================
echo.
pause
