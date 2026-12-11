@echo off
setlocal
cd /d "%~dp0"

set "PY_EXE=src\Backend\.venv\Scripts\python.exe"
set "MANAGE_PY=src\Backend\manage.py"
set "ENV_FILE=src\Backend\.env"
set "ENV_EXAMPLE=src\Backend\.env.example"

if not exist "%PY_EXE%" (
    echo [ERROR] Python virtual environment not found at:
    echo   %PY_EXE%
    pause
    exit /b 1
)

if not exist "%ENV_FILE%" (
    if exist "%ENV_EXAMPLE%" (
        copy /Y "%ENV_EXAMPLE%" "%ENV_FILE%" >nul
        echo [INFO] Created %ENV_FILE% from .env.example.
    )
)

echo ============================================================
echo   One Day Hospital - Startup
echo ============================================================
"%PY_EXE%" -c "import os, sys; sys.path.insert(0, 'src/Backend'); os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings'); import django; django.setup(); from django.conf import settings; from accounts.sms import active_sms_provider, delivery_channel; email_ok = settings.EMAIL_BACKEND == 'django.core.mail.backends.smtp.EmailBackend'; sms_p = active_sms_provider(); ch = delivery_channel().upper(); print('[OK]   Email SMTP:', settings.EMAIL_HOST_USER if email_ok else '[WARN] Not configured in src\\Backend\\.env'); print(f'[OK]   Phone OTP ({ch}): {sms_p}' if sms_p else '[WARN] Phone OTP: Not configured in src\\Backend\\.env')"

netstat -ano | findstr ":8000 " | findstr "LISTENING" >nul 2>&1
if %errorlevel%==0 (
    echo.
    echo [INFO] One Day Hospital is already running on http://127.0.0.1:8000/
    choice /C RO /N /T 5 /D O /M "Press [R] to restart with latest code/.env, or [O] to open browser (auto in 5s): "
    if errorlevel 2 (
        start "" "http://127.0.0.1:8000/"
        exit /b 0
    )
    echo Restarting server on port 8000...
    for /f "tokens=5" %%a in ('netstat -ano ^| findstr ":8000 " ^| findstr "LISTENING"') do taskkill /PID %%a /F >nul 2>&1
    timeout /t 1 /nobreak >nul
)

echo.
echo Applying database migrations...
"%PY_EXE%" "%MANAGE_PY%" migrate --noinput
if errorlevel 1 (
    echo.
    echo [ERROR] Database migration failed. Make sure PostgreSQL is running.
    pause
    exit /b 1
)

echo.
echo Starting One Day Hospital server on http://127.0.0.1:8000/ ...
echo Keep this window open while using the website. Press Ctrl+C to stop.
echo.

start "" /b powershell -NoProfile -WindowStyle Hidden -Command "for ($i = 0; $i -lt 30; $i++) { try { $r = Invoke-WebRequest -Uri 'http://127.0.0.1:8000/' -UseBasicParsing -TimeoutSec 1; if ($r.StatusCode -ge 200) { Start-Process 'http://127.0.0.1:8000/'; break } } catch {}; Start-Sleep -Milliseconds 500 }"
"%PY_EXE%" "%MANAGE_PY%" runserver 127.0.0.1:8000
pause
