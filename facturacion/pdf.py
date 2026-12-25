"""Generación del PDF de facturas y proformas (formato del ejemplo, con logo)."""
from django.shortcuts import get_object_or_404

from core.perms import grupo_requerido
from core.pdf import renderizar_pdf
from core.utils import numero_a_letras
from facturacion.models import Factura


@grupo_requerido('facturacion')
def factura_pdf(request, pk):
    factura = get_object_or_404(Factura, pk=pk)
    grupos = factura.grupos_dias
    subtotales = []
    total = 0
    for _fecha, lineas in grupos:
        subtotal = sum((l.total for l in lineas), 0)
        total += subtotal
        subtotales.append(subtotal)

    es_proforma = factura.estado in ('BORRADOR', 'PROFORMA')
    documento = 'PROFORMA' if es_proforma else 'FACTURA'
    contexto = {
        'factura': factura,
        'grupos': grupos,
        'subtotales': subtotales,
        'total_general': total,
        'importe_letras': numero_a_letras(total),
        'documento': documento,
        'es_proforma': es_proforma,
    }
    nombre = (f'{documento}_{factura.numero:03d}_{factura.cliente.nombre}'
              .replace(' ', '_'))
    return renderizar_pdf(request, 'facturacion/pdf_factura.html', contexto,
                          f'{nombre}.pdf')
