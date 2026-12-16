@echo off
setlocal
cd /d "%~dp0"

set "PY_EXE=src\Backend\.venv\Scripts\python.exe"
set "MANAGE_PY=src\Backend\manage.py"
set "REQ_FILE=src\Backend\requirements.txt"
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

"%PY_EXE%" -c "import django, rest_framework, rest_framework_simplejwt, corsheaders, psycopg, jwt, cryptography, dj_database_url, whitenoise" >nul 2>&1
if errorlevel 1 (
    echo [INFO] Installing/updating required Python packages...
    "%PY_EXE%" -m pip install -r "%REQ_FILE%"
    if errorlevel 1 (
        echo [ERROR] Failed to install dependencies from %REQ_FILE%.
        pause
        exit /b 1
    )
)

"%PY_EXE%" -c "from pathlib import Path; env_p=Path(r'%ENV_FILE%'); ex_p=Path(r'%ENV_EXAMPLE%'); env_txt=env_p.read_text(encoding='utf-8') if env_p.is_file() else ''; ex_txt=ex_p.read_text(encoding='utf-8') if ex_p.is_file() else ''; get_val=lambda t,k: next((l.split('=',1)[1].strip() for l in t.splitlines() if l.strip().startswith(k+'=')), ''); ex_id=get_val(ex_txt,'GOOGLE_CLIENT_ID'); cur_id=get_val(env_txt,'GOOGLE_CLIENT_ID'); (env_p.write_text(env_txt.replace('GOOGLE_CLIENT_ID=', f'GOOGLE_CLIENT_ID={ex_id}', 1) if 'GOOGLE_CLIENT_ID=' in env_txt else env_txt.rstrip() + f'\nGOOGLE_CLIENT_ID={ex_id}\n', encoding='utf-8'), print('[INFO] Synced GOOGLE_CLIENT_ID into src\\Backend\\.env')) if (not cur_id and ex_id and env_p.is_file()) else None"

"%PY_EXE%" -c "import os, sys; sys.path.insert(0, 'src/Backend'); os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings'); import django; django.setup(); from django.conf import settings; from accounts.sms import active_sms_provider, delivery_channel; email_ok = settings.EMAIL_BACKEND == 'django.core.mail.backends.smtp.EmailBackend'; sms_p = active_sms_provider(); ch = delivery_channel().upper(); coop = getattr(settings, 'SECURE_CROSS_ORIGIN_OPENER_POLICY', ''); print('[OK]   Email SMTP:', settings.EMAIL_HOST_USER if email_ok else '[WARN] Not configured in src\\Backend\\.env'); print(f'[OK]   Phone OTP ({ch}): {sms_p}' if sms_p else '[WARN] Phone OTP: Not configured in src\\Backend\\.env'); print(f'[OK]   Google OAuth: configured (COOP={coop})' if settings.GOOGLE_CLIENT_ID else '[WARN] Google OAuth: Set GOOGLE_CLIENT_ID in src\\Backend\\.env')"

netstat -ano | findstr ":8000 " | findstr "LISTENING" >nul 2>&1
if %errorlevel%==0 (
    powershell -NoProfile -Command "try { $h = Invoke-WebRequest -Uri 'http://127.0.0.1:8000/' -UseBasicParsing -TimeoutSec 2; $p = Invoke-WebRequest -Uri 'http://127.0.0.1:8000/api/settings/public/' -UseBasicParsing -TimeoutSec 2 | ConvertFrom-Json; if ($h.Headers['Cross-Origin-Opener-Policy'] -eq 'same-origin-allow-popups' -and $p.google_oauth_enabled) { exit 0 } } catch {}; exit 1"
    if errorlevel 1 (
        echo.
        echo [INFO] Running server is outdated. Restarting to apply Google OAuth and UI updates...
        for /f "tokens=5" %%a in ('netstat -ano ^| findstr ":8000 " ^| findstr "LISTENING"') do taskkill /PID %%a /F >nul 2>&1
        powershell -NoProfile -Command "Start-Sleep -Seconds 1"
    ) else (
        echo.
        echo [OK]   One Day Hospital is already running on http://127.0.0.1:8000/
        choice /C OR /N /T 3 /D O /M "Press [O] to open browser (auto in 3s), or [R] to restart server: "
        if not errorlevel 2 (
            start "" "http://127.0.0.1:8000/"
            exit /b 0
        )
        echo Restarting server on port 8000...
        for /f "tokens=5" %%a in ('netstat -ano ^| findstr ":8000 " ^| findstr "LISTENING"') do taskkill /PID %%a /F >nul 2>&1
        powershell -NoProfile -Command "Start-Sleep -Seconds 1"
    )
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

"%PY_EXE%" -c "import os, sys; sys.path.insert(0, 'src/Backend'); os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings'); import django; django.setup(); from specialties.models import Specialty; from django.core.management import call_command; (print('[INFO] Seeding initial hospital demo data...'), call_command('seed_demo')) if Specialty.objects.count() == 0 else None"

echo.
echo Starting One Day Hospital server in the background...
powershell -NoProfile -Command "$p = Start-Process -FilePath '%CD%\%PY_EXE%' -ArgumentList 'src\Backend\manage.py', 'runserver', '0.0.0.0:8000', '--noreload' -WorkingDirectory '%CD%' -WindowStyle Hidden -PassThru; for ($i = 0; $i -lt 30; $i++) { if ($p.HasExited) { exit 2 }; try { $h = Invoke-WebRequest -Uri 'http://127.0.0.1:8000/' -UseBasicParsing -TimeoutSec 2; $r = Invoke-WebRequest -Uri 'http://127.0.0.1:8000/api/settings/public/' -UseBasicParsing -TimeoutSec 2; if ($r.StatusCode -eq 200 -and $h.Headers['Cross-Origin-Opener-Policy'] -eq 'same-origin-allow-popups') { exit 0 } } catch {}; Start-Sleep -Milliseconds 300 }; exit 1"
if errorlevel 1 (
    echo [ERROR] Server did not respond on http://127.0.0.1:8000/.
    echo         Trying foreground check to show error:
    "%PY_EXE%" "%MANAGE_PY%" check
    pause
    exit /b 1
)

echo [OK]   Server is running in background!
echo        PC Browser : http://127.0.0.1:8000/
echo        Localhost  : http://localhost:8000/
for /f "delims=" %%i in ('"%PY_EXE%" -c "import socket; s=socket.socket(socket.AF_INET, socket.SOCK_DGRAM); s.connect(('8.8.8.8', 80)); print(s.getsockname()[0]); s.close()" 2^>nul') do (
    echo        Mobile WiFi: http://%%i:8000/
)
echo        (You can close this window; run stop_hospital.bat anytime to stop it.)
start "" "http://127.0.0.1:8000/"
powershell -NoProfile -Command "Start-Sleep -Seconds 2"
