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
echo   One Day Hospital - Local Server Launcher
echo ============================================================
"%PY_EXE%" -c "import os, sys; sys.path.insert(0, 'src/Backend'); os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings'); import django; django.setup(); from django.conf import settings; from accounts.sms import active_sms_provider, delivery_channel; email_ok = settings.EMAIL_BACKEND == 'django.core.mail.backends.smtp.EmailBackend'; sms_p = active_sms_provider(); ch = delivery_channel().upper(); print('[OK]   Email SMTP:', settings.EMAIL_HOST_USER if email_ok else '[WARN] Not configured in src\\Backend\\.env'); print(f'[OK]   Phone OTP ({ch}): {sms_p}' if sms_p else '[WARN] Phone OTP: Not configured in src\\Backend\\.env')"

netstat -ano | findstr ":8000 " | findstr "LISTENING" >nul 2>&1
if %errorlevel%==0 (
    echo.
    echo [OK]   One Day Hospital is already running on http://127.0.0.1:8000/
    choice /C OR /N /T 3 /D O /M "Press [O] to open browser (auto in 3s), or [R] to restart server: "
    if not errorlevel 2 (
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
echo Starting One Day Hospital server in the background...
powershell -NoProfile -Command "Start-Process -FilePath '%CD%\%PY_EXE%' -ArgumentList '%CD%\%MANAGE_PY%', 'runserver', '0.0.0.0:8000', '--noreload' -WorkingDirectory '%CD%' -WindowStyle Hidden"

powershell -NoProfile -Command "for ($i = 0; $i -lt 30; $i++) { try { $r = Invoke-WebRequest -Uri 'http://127.0.0.1:8000/api/settings/public/' -UseBasicParsing -TimeoutSec 2; if ($r.StatusCode -eq 200) { exit 0 } } catch {}; Start-Sleep -Milliseconds 400 }; exit 1"
if errorlevel 1 (
    echo [ERROR] Server did not respond on http://127.0.0.1:8000/.
    pause
    exit /b 1
)

echo [OK]   Server is running in background!
echo        PC Browser : http://127.0.0.1:8000/
for /f "delims=" %%i in ('"%PY_EXE%" -c "import socket; s=socket.socket(socket.AF_INET, socket.SOCK_DGRAM); s.connect(('8.8.8.8', 80)); print(s.getsockname()[0]); s.close()" 2^>nul') do (
    echo        Mobile WiFi: http://%%i:8000/
)
echo        (You can close this window; run stop_hospital.bat anytime to stop it.)
start "" "http://127.0.0.1:8000/"
timeout /t 3 /nobreak >nul
