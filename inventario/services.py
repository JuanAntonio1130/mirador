"""Servicios de cálculo: consumo de insumos, estimaciones y lista de compras.

Motor compartido por:
  - Factura.recalcular_consumo() (cálculo automático al guardar)
  - Estimador de nuevos eventos (analisis)
  - Lista de compras automática (analisis)
Los importes se calculan con Decimal; NumPy se reserva para las proyecciones.
"""
from contextlib import contextmanager
from contextvars import ContextVar
from decimal import Decimal, ROUND_HALF_UP

from django.db.models import Sum
from django.utils import timezone


_CANTIDAD_PRECISION = Decimal('0.001')
_IMPORTE_PRECISION = Decimal('0.01')
_RECALCULO_CONSUMO_ACTIVO = ContextVar('recalculo_consumo_activo', default=True)


@contextmanager
def suspender_recalculo_consumo():
    token = _RECALCULO_CONSUMO_ACTIVO.set(False)
    try:
        yield
    finally:
        _RECALCULO_CONSUMO_ACTIVO.reset(token)


def recalculo_consumo_activo():
    return _RECALCULO_CONSUMO_ACTIVO.get()


def calcular_consumo_total(factura):
    """Agrega el consumo por insumo de un evento real.
    Devuelve lista de dicts: {insumo, cantidad, costo} ordenada por categoría/nombre."""
    menus = (factura.lineas.filter(menu__isnull=False)
             .values('menu_id')
             .annotate(comensales=Sum('comensales')))
    comensales_por_menu = {
        fila['menu_id']: fila['comensales'] or 0
        for fila in menus
    }
    if not comensales_por_menu:
        return []

    from inventario.models import RecetaDetalle
    recetas = RecetaDetalle.objects.filter(
        menu_id__in=comensales_por_menu
    ).values_list(
        'menu_id', 'insumo_id', 'cantidad', 'insumo__nombre', 'insumo__categoria',
        'insumo__unidad', 'insumo__costo_unitario')
    insumos = {}
    for menu_id, insumo_id, cantidad, nombre, categoria, unidad, costo in recetas:
        cantidad_total = Decimal(cantidad) * comensales_por_menu[menu_id]
        importe = cantidad_total * Decimal(costo)
        if insumo_id not in insumos:
            insumos[insumo_id] = {
                'insumo_id': insumo_id,
                'nombre': nombre,
                'categoria': categoria,
                'unidad': unidad,
                'cantidad': Decimal('0'),
                'costo': Decimal('0'),
            }
        insumos[insumo_id]['cantidad'] += cantidad_total
        insumos[insumo_id]['costo'] += importe

    resultado = []
    for insumo in insumos.values():
        insumo['cantidad'] = insumo['cantidad'].quantize(
            _CANTIDAD_PRECISION, rounding=ROUND_HALF_UP)
        insumo['costo'] = insumo['costo'].quantize(
            _IMPORTE_PRECISION, rounding=ROUND_HALF_UP)
        resultado.append(insumo)
    return sorted(resultado, key=lambda fila: (fila['categoria'], fila['nombre']))


def recalcular_consumo_factura(factura):
    """Guarda en ConsumoEvento el consumo calculado de la factura."""
    from inventario.models import ConsumoEvento

    resultado = calcular_consumo_total(factura)
    ids_validos = {r['insumo_id'] for r in resultado}
    existentes = {
        consumo.insumo_id: consumo
        for consumo in ConsumoEvento.objects.filter(factura=factura)
    }
    actualizar = []
    crear = []
    recalculado = timezone.now()
    for fila in resultado:
        consumo = existentes.get(fila['insumo_id'])
        if consumo is None:
            crear.append(ConsumoEvento(
                factura_id=factura.pk,
                insumo_id=fila['insumo_id'],
                cantidad=fila['cantidad'],
                costo=fila['costo'],
            ))
        else:
            consumo.cantidad = fila['cantidad']
            consumo.costo = fila['costo']
            consumo.recalculado = recalculado
            actualizar.append(consumo)

    if ids_validos:
        ConsumoEvento.objects.filter(factura=factura).exclude(
            insumo_id__in=ids_validos
        ).delete()
    else:
        ConsumoEvento.objects.filter(factura=factura).delete()
    if actualizar:
        ConsumoEvento.objects.bulk_update(
            actualizar, ['cantidad', 'costo', 'recalculado'])
    if crear:
        ConsumoEvento.objects.bulk_create(crear)
    return resultado


def estimar_evento(comensales: int, dias: int, menus, margen: Decimal = Decimal('0.35')):
    """Estimación para un evento hipotético (nuevo evento con menús seleccionados).

    menus: lista de objetos Menu.
    Devuelve dict con insumos, costos, ingresos y precio sugerido."""
    if comensales < 1:
        raise ValueError('Debe indicar al menos un comensal.')
    if dias < 1:
        raise ValueError('Debe indicar al menos un día.')

    insumos_agrupados = {}
    for menu in menus:
        for r in menu.recetas.select_related('insumo'):
            cantidad = r.cantidad * comensales * dias
            costo_unitario = r.insumo.costo_unitario
            insumo = insumos_agrupados.setdefault(r.insumo_id, {
                'insumo_id': r.insumo_id,
                'nombre': r.insumo.nombre,
                'categoria': r.insumo.categoria,
                'unidad': r.insumo.unidad,
                'costo_unitario': costo_unitario,
                'cantidad': Decimal('0'),
            })
            insumo['cantidad'] += cantidad

    if not insumos_agrupados:
        return {'insumos': [], 'costo_total': Decimal('0'), 'costo_por_comensal': Decimal('0'),
                'ingreso_total': Decimal('0'), 'precio_sugerido': Decimal('0'),
                'margen': margen, 'dias': dias, 'comensales': comensales, 'menus': menus}

    insumos = [
        {
            **fila,
            'cantidad': fila['cantidad'].quantize(
                _CANTIDAD_PRECISION, rounding=ROUND_HALF_UP),
            'costo_unitario': fila['costo_unitario'].quantize(
                _IMPORTE_PRECISION, rounding=ROUND_HALF_UP),
            'costo': (fila['cantidad'] * fila['costo_unitario']).quantize(
                _IMPORTE_PRECISION, rounding=ROUND_HALF_UP),
        }
        for fila in sorted(
            insumos_agrupados.values(),
            key=lambda insumo: (insumo['categoria'], insumo['nombre'])
        )
    ]
    costo_total = sum((i['costo'] for i in insumos), Decimal('0'))
    ingreso_total = Decimal(str(comensales * dias)) * sum(
        (m.precio_comensal for m in menus), Decimal('0'))
    costo_por_comensal = (costo_total / Decimal(comensales * dias)).quantize(Decimal('0.01'))
    # Precio sugerido: costo por comensal + margen, redondeado hacia arriba al
    # franco entero (Decimal('10') cuantiza a exponente 0 = unidades)
    precio_sugerido = (costo_por_comensal * (Decimal('1') + margen)).quantize(
        Decimal('10'), rounding='ROUND_UP')
    return {
        'insumos': insumos,
        'costo_total': costo_total,
        'costo_por_comensal': costo_por_comensal,
        'ingreso_total': ingreso_total,
        'precio_sugerido': precio_sugerido,
        'margen': margen,
        'dias': dias,
        'comensales': comensales,
        'menus': menus,
    }


def tendencia_mensual(valores: list[float]) -> dict:
    """Regresión lineal simple (NumPy) sobre una serie mensual; proyecta el siguiente punto."""
    import numpy as np
    if len(valores) < 2:
        return {'pendiente': 0.0, 'proyeccion': valores[0] if valores else 0.0}
    x = np.arange(len(valores), dtype=float)
    y = np.array(valores, dtype=float)
    pendiente, inter = np.polyfit(x, y, 1)
    proyeccion = float(pendiente * len(valores) + inter)
    return {'pendiente': float(pendiente), 'proyeccion': max(0.0, proyeccion)}
