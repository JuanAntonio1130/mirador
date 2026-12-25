@echo off
REM ============================================================
REM  Arranque rapido en WINDOWS - Restaurante El Mirador de Kilimanjaro
REM  Requisito: Python 3.11 o superior instalado y en el PATH
REM  Acceso local: http://127.0.0.1:8001
REM  La contrasena inicial se muestra una sola vez al crear el usuario root.
REM ============================================================
title Restaurante El Mirador de Kilimanjaro
cd /d "%~dp0"

if not defined MIRADOR_PORT set "MIRADOR_PORT=8001"

if not exist .venv (
    echo === Creando entorno virtual ^(primera vez^) ===
    python -m venv .venv || goto :error
    .venv\Scripts\python.exe -m pip install --quiet -r requirements.txt || goto :error
)

if not exist .venv\Scripts\python.exe goto :error
if not exist .venv\Scripts\waitress-serve.exe (
    echo === Instalando dependencias actualizadas ===
    .venv\Scripts\python.exe -m pip install -r requirements.txt || goto :error
)

if not exist .secret-key (
    .venv\Scripts\python -c "import secrets; print(secrets.token_urlsafe(64))" > .secret-key
    if errorlevel 1 goto :error
)
set /p SECRET_KEY=<.secret-key
set "DEBUG=0"
set "PYTHONUTF8=1"
set "ALLOWED_HOSTS=127.0.0.1,localhost"
if not defined DATA_DIR set "DATA_DIR=%CD%\data"

echo === Comprobando el puerto %MIRADOR_PORT% ===
.venv\Scripts\python.exe -c "import socket,sys;s=socket.socket();s.settimeout(.5);r=s.connect_ex(('127.0.0.1',int(sys.argv[1])));s.close();sys.exit(0 if r==0 else 1)" %MIRADOR_PORT%
if not errorlevel 1 (
    echo El puerto %MIRADOR_PORT% ya esta ocupado.
    echo Si Mirador ya esta abierto, visite http://127.0.0.1:%MIRADOR_PORT%
    echo Si es otra aplicacion, cambie MIRADOR_PORT en este archivo.
    exit /b 2
)

echo === Aplicando migraciones ===
.venv\Scripts\python.exe manage.py migrate --noinput || goto :error
echo === Creando usuario root ^(si no existe^) ===
.venv\Scripts\python.exe manage.py seed --solo-estructura || goto :error
echo === Recopilando archivos estaticos ===
.venv\Scripts\python.exe manage.py collectstatic --noinput || goto :error

echo.
echo ============================================================
echo   Servidor iniciado. Abra en su navegador:
echo       http://127.0.0.1:%MIRADOR_PORT%
echo   Usuario root: Juan Antonio
echo   La contrasena inicial aparecio al ejecutar seed, solo si se creo el usuario.
echo   Servidor local, no accesible desde otros equipos.
echo   Para detener: cierre esta ventana o pulse Ctrl+C
echo ============================================================
.venv\Scripts\waitress-serve.exe --listen=127.0.0.1:%MIRADOR_PORT% --threads=4 config.wsgi:application
goto :eof

:error
echo.
echo ERROR: revise que Python 3.11+ este instalado y en el PATH,
echo que haya conexion a internet para instalar dependencias,
echo y que el puerto %MIRADOR_PORT% este disponible.
if not defined MIRADOR_BACKGROUND pause
exit /b 1
