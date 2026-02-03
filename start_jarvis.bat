@echo off
REM ===================================================================
REM JARVIS LAUNCHER - With UTF-8 Encoding Fix
REM ===================================================================

REM Set UTF-8 encoding
chcp 65001 >nul 2>&1

REM Set Python environment
set PYTHONIOENCODING=utf-8
set PYTHONUTF8=1

REM Clear screen
cls

echo ====================================================================
echo                   JARVIS STANDALONE - LAUNCHER
echo ====================================================================
echo.

REM Check Python
python --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python not found!
    echo Please install Python 3.8+ and add to PATH
    pause
    exit /b 1
)

echo [INFO] Starting Jarvis...
echo.

REM Run Jarvis with proper encoding
python jarvis_standalone.py %*

REM Check exit code
if errorlevel 1 (
    echo.
    echo [ERROR] Jarvis exited with error
    pause
)