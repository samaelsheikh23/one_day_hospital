@echo off
setlocal
echo Stopping One Day Hospital server on port 8000...
set "FOUND=0"
for /f "tokens=5" %%a in ('netstat -ano ^| findstr ":8000 " ^| findstr "LISTENING"') do (
    set "FOUND=1"
    taskkill /PID %%a /F >nul 2>&1
)
if "%FOUND%"=="1" (
    echo [OK] Server stopped.
) else (
    echo [INFO] Server was not running on port 8000.
)
timeout /t 2 /nobreak >nul
