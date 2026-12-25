"""PDFs firmables: nómina mensual del restaurante y planilla de pago por evento."""
from django.shortcuts import get_object_or_404

from core.perms import grupo_requerido
from core.pdf import renderizar_pdf
from personal.models import NominaEvento, NominaMensual


@grupo_requerido('personal')
def nomina_mensual_pdf(request, pk):
    nomina = get_object_or_404(NominaMensual, pk=pk)
    lineas = nomina.lineas.select_related('empleado').order_by('empleado__nombre')
    contexto = {
        'nomina': nomina,
        'lineas': lineas,
        'total_neto': nomina.total_neto,
    }
    return renderizar_pdf(request, 'personal/pdf_nomina_mensual.html', contexto,
                          f'Nomina_{nomina.get_mes_nombre()}_{nomina.anio}.pdf')


@grupo_requerido('personal')
def nomina_evento_pdf(request, pk):
    nomina = get_object_or_404(NominaEvento, pk=pk)
    factura = nomina.factura
    lineas = nomina.lineas.select_related('empleado').order_by('empleado__nombre')
    fechas = sorted(f for f in factura.lineas.values_list('fecha', flat=True))
    fecha_inicio = fechas[0] if fechas else None
    fecha_fin = fechas[-1] if fechas else None
    contexto = {
        'nomina': nomina,
        'factura': factura,
        'lineas': lineas,
        'total_pagar': nomina.total_pagar,
        'titulo2': f'Factura N° {factura.numero:03d} — Cliente {factura.cliente.nombre}',
        'fecha_inicio': fecha_inicio,
        'fecha_fin': fecha_fin,
    }
    return renderizar_pdf(request, 'personal/pdf_nomina_evento.html', contexto,
                          f'Planilla_Evento_{factura.numero:03d}_{factura.cliente.nombre}'
                          .replace(' ', '_') + '.pdf')
