#!/bin/bash
set -e

echo "» Aplicando migraciones…"
python manage.py migrate --noinput

echo "» Recopilando archivos estáticos…"
python manage.py collectstatic --noinput

echo "» Inicializando grupos, usuario root y empresa…"
python manage.py seed --solo-estructura

echo "» Arrancando Gunicorn en 0.0.0.0:${PORT:-8000}…"
exec gunicorn config.wsgi:application --bind "0.0.0.0:${PORT:-8000}" --workers 3 --threads 2 --timeout 120
