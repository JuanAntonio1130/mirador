"""
Configuración Django — Restaurante El Mirador de Kilimanjaro (Bata, Litoral).

Variables de entorno admitidas (ver .env.example):
  SECRET_KEY, DEBUG, ALLOWED_HOSTS, DATA_DIR
"""
import os
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parent.parent

# Carpeta de datos: base de datos SQLite + archivos subidos (logo, sello, firma).
DATA_DIR = Path(os.environ.get('DATA_DIR', BASE_DIR / 'data')).resolve()
DATA_DIR.mkdir(parents=True, exist_ok=True)
MEDIA_ROOT = DATA_DIR / 'media'
MEDIA_ROOT.mkdir(parents=True, exist_ok=True)

DEBUG = os.environ.get('DEBUG', '0') == '1'
SECRET_KEY = os.environ.get('SECRET_KEY')
if not SECRET_KEY:
    if not DEBUG:
        raise ImproperlyConfigured('Defina SECRET_KEY para ejecutar en producción.')
    SECRET_KEY = 'solo-para-desarrollo-local-no-usar-en-produccion'
elif not DEBUG and (
    'REEMPLAZAR' in SECRET_KEY.upper()
    or SECRET_KEY == 'cambie-esta-clave-por-una-larga-y-aleatoria'
    or SECRET_KEY == 'solo-para-desarrollo-local-no-usar-en-produccion'
):
    raise ImproperlyConfigured('Cambie SECRET_KEY por un valor aleatorio privado.')

hosts = os.environ.get('ALLOWED_HOSTS')
if hosts is None:
    ALLOWED_HOSTS = ['*'] if DEBUG else ['localhost', '127.0.0.1']
else:
    ALLOWED_HOSTS = [h.strip() for h in hosts.split(',') if h.strip()]

INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    # Apps de la plataforma
    'core',
    'clientes',
    'facturacion',
    'inventario',
    'analisis',
    'personal',
    'reportes',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'whitenoise.middleware.WhiteNoiseMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'config.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [BASE_DIR / 'templates'],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
                'core.context_processors.empresa_global',
            ],
        },
    },
]

WSGI_APPLICATION = 'config.wsgi.application'

DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': DATA_DIR / 'db.sqlite3',
    }
}

AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator', 'OPTIONS': {'min_length': 8}},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]

LANGUAGE_CODE = 'es'
TIME_ZONE = 'Africa/Malabo'
USE_I18N = True
USE_TZ = True

STATIC_URL = 'static/'
STATICFILES_DIRS = [BASE_DIR / 'static']
STATIC_ROOT = BASE_DIR / 'staticfiles'
STATIC_ROOT.mkdir(parents=True, exist_ok=True)  # WhiteNoise lo exige al arrancar
STORAGES = {
    'default': {'BACKEND': 'django.core.files.storage.FileSystemStorage'},
    # Con DEBUG activo no se exige el manifiesto (runserver sin collectstatic);
    # en producción/Docker el entrypoint ejecuta collectstatic y usa manifiesto.
    'staticfiles': {
        'BACKEND': ('whitenoise.storage.CompressedManifestStaticFilesStorage'
                    if not DEBUG else
                    'whitenoise.storage.CompressedStaticFilesStorage'),
    },
}
MEDIA_URL = '/media/'

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

# Autenticación
LOGIN_URL = '/login/'
LOGIN_REDIRECT_URL = '/'
LOGOUT_REDIRECT_URL = '/login/'
