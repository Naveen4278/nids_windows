@echo off
setlocal enabledelayedexpansion

set PURGE=false
if "%1"=="--purge" set PURGE=true
if "%1"=="-v" set PURGE=true

echo ======================================================================
echo  Stopping Enhanced NIDS Docker Containers on Windows
echo ======================================================================

where docker >nul 2>nul
if %errorlevel% neq 0 (
    echo ERROR: Docker is not installed or not in PATH.
    exit /b 1
)

if "%PURGE%"=="true" (
    echo Purging all persistent data volumes...
    docker compose --profile local --profile distributed down -v --remove-orphans
) else (
    docker compose --profile local --profile distributed down --remove-orphans
)

echo All Enhanced NIDS Docker services stopped.

