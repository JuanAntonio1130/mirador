"""Lista de compras automática para un evento estimado (PDF y CSV)."""
import csv
import datetime as dt

from django.http import HttpResponse, HttpResponseBadRequest

from core.perms import grupo_requerido
from core.pdf import renderizar_pdf
from inventario.models import Menu
from inventario.services import estimar_evento


def _parametros(request):
    try:
        comensales = int(request.GET.get('comensales', 0) or 0)
        dias = int(request.GET.get('dias', 1) or 1)
    except (TypeError, ValueError) as exc:
        raise ValueError('Comensales y días deben ser números enteros.') from exc
    menu_ids = [x for x in request.GET.getlist('menus') if x.isdigit()]
    menus = list(Menu.objects.filter(id__in=menu_ids, activo=True))
    if comensales < 1 or dias < 1 or not menus:
        raise ValueError('Indique al menos un comensal, un día y un menú activo.')
    fecha = request.GET.get('fecha_inicio', '')
    try:
        fecha = dt.date.fromisoformat(fecha)
    except ValueError:
        fecha = None
    return comensales, dias, menus, fecha


@grupo_requerido('analisis')
def lista_compras_pdf(request):
    try:
        comensales, dias, menus, fecha = _parametros(request)
    except ValueError as exc:
        return HttpResponseBadRequest(str(exc))
    resultado = estimar_evento(comensales, dias, menus)
    por_categoria = {}
    for fila in resultado['insumos']:
        por_categoria.setdefault(fila['categoria'], []).append(fila)
    contexto = {
        'resultado': resultado,
        'por_categoria': sorted(por_categoria.items()),
        'fecha': fecha,
        'menus_nombres': ', '.join(m.nombre for m in menus),
    }
    return renderizar_pdf(request, 'analisis/pdf_lista_compras.html', contexto,
                          'Lista_de_Compras.pdf')


@grupo_requerido('analisis')
def lista_compras_csv(request):
    try:
        comensales, dias, menus, _fecha = _parametros(request)
    except ValueError as exc:
        return HttpResponseBadRequest(str(exc))
    resultado = estimar_evento(comensales, dias, menus)
    respuesta = HttpResponse(content_type='text/csv; charset=utf-8')
    respuesta['Content-Disposition'] = 'attachment; filename="lista_compras.csv"'
    writer = csv.writer(respuesta, delimiter=';')
    writer.writerow(['Lista de compras — Evento estimado'])
    writer.writerow([f'Comensales: {comensales}; Días: {dias}; '
                     f'Menús: {", ".join(m.nombre for m in menus)}'])
    writer.writerow([])
    writer.writerow(['Insumo', 'Categoría', 'Cantidad', 'Unidad',
                     'Costo unitario (FCFA)', 'Costo total (FCFA)'])
    for i in resultado['insumos']:
        writer.writerow([i['nombre'], i['categoria'], i['cantidad'], i['unidad'],
                         i['costo_unitario'], i['costo']])
    writer.writerow([])
    writer.writerow(['COSTO TOTAL ESTIMADO', '', '', '', '', resultado['costo_total']])
    writer.writerow(['PRECIO SUGERIDO POR COMENSAL', '', '', '', '',
                     resultado['precio_sugerido']])
    return respuesta
