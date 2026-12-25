"""Filtros de plantilla: formato FCFA y conversión de imágenes a data-URI para PDFs."""
import base64

from django import template

from core.utils import formato_xaf

register = template.Library()


@register.filter
def xaf(valor):
    """Formato monetario local: 3000000 -> '3.000.000'."""
    try:
        return formato_xaf(valor)
    except Exception:
        return valor


@register.filter
def b64img(archivo_campo):
    """Devuelve una imagen subida (ImageField) como data-URI base64 para WeasyPrint.
    Si no hay archivo, devuelve cadena vacía."""
    try:
        if not archivo_campo:
            return ''
        with archivo_campo.open('rb') as fh:
            data = base64.b64encode(fh.read()).decode('ascii')
        nombre = str(archivo_campo.name).lower()
        mime = 'image/png' if nombre.endswith('.png') else 'image/jpeg'
        return f'data:{mime};base64,{data}'
    except Exception:
        return ''


@register.simple_tag
def subtotal_lineas(lineas):
    """Suma el total de una lista de líneas de factura."""
    total = 0
    for l in lineas:
        total += l.total
    return formato_xaf(total)


@register.filter
def index(lista, i):
    """lista[index] para plantillas (usado en subtotales por día)."""
    try:
        return lista[int(i)]
    except Exception:
        return None


@register.filter
def etiqueta_estado(estado):
    etiquetas = {
        'BORRADOR': 'Borrador', 'PROFORMA': 'Proforma',
        'FINAL': 'Factura Final', 'PAGADA': 'Pagada',
    }
    return etiquetas.get(estado, estado)
