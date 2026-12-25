"""Utilidades del núcleo: moneda, número en letras y respaldo de la base de datos."""
import io
import zipfile
from decimal import Decimal, ROUND_HALF_UP

from django.conf import settings

# ------------------------------------------------------------------ moneda ---

def formato_xaf(valor) -> str:
    """Formatea un importe al estilo local: separador de miles con punto.
    Ej.: 3000000 -> '3.000.000'; 1250.5 -> '1.250,50'."""
    v = Decimal(str(valor)).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
    if v == v.to_integral_value():
        return f'{int(v):,}'.replace(',', '.')
    ent, dec = f'{v:.2f}'.split('.')
    return f'{int(ent):,}'.replace(',', '.') + ',' + dec


# ------------------------------------------------------------- en letras -----

_UNIDADES = [
    'cero', 'uno', 'dos', 'tres', 'cuatro', 'cinco', 'seis', 'siete', 'ocho',
    'nueve', 'diez', 'once', 'doce', 'trece', 'catorce', 'quince', 'dieciséis',
    'diecisiete', 'dieciocho', 'diecinueve', 'veinte',
]
_DECENAS = {30: 'treinta', 40: 'cuarenta', 50: 'cincuenta', 60: 'sesenta',
            70: 'setenta', 80: 'ochenta', 90: 'noventa'}
_CENTENAS = {200: 'doscientos', 300: 'trescientos', 400: 'cuatrocientos',
             500: 'quinientos', 600: 'seiscientos', 700: 'setecientos',
             800: 'ochocientos', 900: 'novecientos'}


def _decenas_y(n: int) -> str:  # 0..99
    if n < 21:
        return _UNIDADES[n]
    if n < 30:  # veintiuno, veintidós, veintitrés...
        especiales = {21: 'veintiuno', 22: 'veintidós', 23: 'veintitrés',
                      26: 'veintiséis'}
        return especiales.get(n, 'veinti' + _UNIDADES[n - 20])
    d, u = (n // 10) * 10, n % 10
    if u == 0:
        return _DECENAS[d]
    return f'{_DECENAS[d]} y {_UNIDADES[u]}'


def _cientos(n: int) -> str:  # 0..999
    if n == 0:
        return ''
    if n < 100:
        return _decenas_y(n)
    if n == 100:
        return 'cien'
    c, resto = n // 100, n % 100
    prefijo = 'ciento' if c == 1 else _CENTENAS[c * 100]
    if resto == 0:
        return prefijo
    return f'{prefijo} {_decenas_y(resto)}'


def _apocope(s: str) -> str:
    """'uno' -> 'un' cuando va antes de 'mil'/'millones' (veintiún, treinta y un)."""
    if s == 'veintiuno':
        return 'veintiún'
    if s.endswith('uno'):
        return s[:-3] + 'un'
    return s


def _numero_a_palabras(n: int) -> str:  # 0..999.999.999.999
    if n == 0:
        return 'cero'
    if n < 1000:
        return _cientos(n)
    if n < 1_000_000:
        miles, resto = divmod(n, 1000)
        prefijo = 'mil' if miles == 1 else f'{_apocope(_cientos(miles))} mil'
        return prefijo if resto == 0 else f'{prefijo} {_cientos(resto)}'
    millones, resto = divmod(n, 1_000_000)
    prefijo = ('un millón' if millones == 1
               else f'{_apocope(_cientos(millones))} millones')
    return prefijo if resto == 0 else f'{prefijo} {_numero_a_palabras(resto)}'


def numero_a_letras(importe, moneda: str = 'francos CFA') -> str:
    """Convierte un importe a su escritura en español.
    Ej.: 1350000 -> 'Un millón trescientos cincuenta mil francos CFA'."""
    n = int(Decimal(str(importe)))
    texto = _numero_a_palabras(n).capitalize()
    return f'{texto} {moneda}' if moneda else texto


# ---------------------------------------------------------------- respaldo ---

MESES_ES = ['Enero', 'Febrero', 'Marzo', 'Abril', 'Mayo', 'Junio', 'Julio',
            'Agosto', 'Septiembre', 'Octubre', 'Noviembre', 'Diciembre']


def crear_respaldo_zip():
    """Crea un ZIP en memoria con la base de datos SQLite y los archivos subidos."""
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, 'w', zipfile.ZIP_DEFLATED) as zf:
        zf.write(settings.DATABASES['default']['NAME'], 'db.sqlite3')
        media_root = settings.MEDIA_ROOT
        if media_root.exists():
            for ruta in media_root.rglob('*'):
                if ruta.is_file():
                    zf.write(ruta, f'media/{ruta.relative_to(media_root)}')
    buffer.seek(0)
    return buffer
