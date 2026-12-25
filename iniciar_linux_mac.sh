#!/usr/bin/env bash
# ============================================================
#  Arranque rápido en LINUX / macOS - Restaurante El Mirador de Kilimanjaro
#  Requisito: Python 3.11+ (en Debian/Ubuntu instale antes:
#    sudo apt install python3-venv libpango-1.0-0 libpangocairo-1.0-0 \
#                     libgdk-pixbuf-2.0-0 fonts-dejavu-core)
#  Al terminar, abra:  http://localhost:8000
#  La contraseña inicial se muestra una sola vez al crear el usuario root.
# ============================================================
set -e
cd "$(dirname "$0")"

if [ ! -d .venv ]; then
    echo "=== Creando entorno virtual (primera vez) ==="
    python3 -m venv .venv
    .venv/bin/pip install --quiet -r requirements.txt
fi

if [ ! -f .secret-key ]; then
    .venv/bin/python -c 'import secrets; print(secrets.token_urlsafe(64))' > .secret-key
    chmod 600 .secret-key
fi
export SECRET_KEY="${SECRET_KEY:-$(cat .secret-key)}"
export DEBUG="${DEBUG:-0}"
export ALLOWED_HOSTS="${ALLOWED_HOSTS:-*}"

echo "=== Aplicando migraciones ==="
.venv/bin/python manage.py migrate
echo "=== Creando usuario root (si no existe) ==="
.venv/bin/python manage.py seed --solo-estructura
echo "=== Recopilando archivos estáticos ==="
.venv/bin/python manage.py collectstatic --noinput

cat <<'BANNER'

============================================================
  Servidor iniciado. Abra en su navegador:
      http://localhost:8000
  Usuario root: Juan Antonio
  La contraseña inicial apareció al ejecutar seed, solo si se creó el usuario.
  Desde otros equipos de la red: http://IP-DE-ESTE-PC:8000
  Para detener: pulse Ctrl+C
============================================================

BANNER

exec .venv/bin/python manage.py runserver 0.0.0.0:8000
