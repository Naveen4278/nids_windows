@echo off
setlocal enabledelayedexpansion

set PROFILE=%1
if "%PROFILE%"=="" set PROFILE=local

echo ======================================================================
echo  Starting Enhanced NIDS Docker Containers on Windows [%PROFILE%]
echo ======================================================================

where docker >nul 2>nul
if %errorlevel% neq 0 (
    echo ERROR: Docker is not installed or not in PATH. Please install Docker Desktop for Windows.
    exit /b 1
)

if not exist ".env.docker" (
    if exist ".env.docker.example" (
        copy .env.docker.example .env.docker >nul
    )
)

if "%PROFILE%"=="local" (
    docker compose --profile local up -d --build
) else if "%PROFILE%"=="distributed" (
    docker compose --profile distributed up -d --build
) else (
    echo Unknown profile: %PROFILE%. Use 'local' or 'distributed'.
    exit /b 1
)

timeout /t 5 /nobreak >nul
docker compose ps

start http://localhost:3000

