"""Reportes PDF y CSV bajo demanda: ventas, consumo, rentabilidad y nómina.

Todos usan el motor WeasyPrint con el logo corporativo (core.pdf.renderizar_pdf).
"""
import calendar
import csv
import datetime as dt

import pandas as pd
from django.db.models import Sum
from django.http import HttpResponse
from django.shortcuts import render
from django.utils import timezone

from core.perms import grupo_requerido
from core.pdf import renderizar_pdf
from core.utils import MESES_ES, numero_a_letras
from facturacion.models import Factura
from inventario.models import ConsumoEvento
from personal.models import NominaEvento, NominaMensual


def _mes_anio(request):
    hoy = timezone.localdate()
    try:
        mes = int(request.GET.get('mes', hoy.month))
        anio = int(request.GET.get('anio', hoy.year))
        if not 1 <= mes <= 12 or not 1 <= anio <= 9999:
            raise ValueError
    except (ValueError, TypeError):
        mes, anio = hoy.month, hoy.year
    ultimo_dia = calendar.monthrange(anio, mes)[1]
    d1 = dt.date(anio, mes, 1)
    d2 = dt.date(anio, mes, ultimo_dia)
    nombre_mes = MESES_ES[mes - 1]
    return d1, d2, mes, anio, nombre_mes


def _facturas_del_periodo(d1, d2, incluir_borradores=False):
    qs = Factura.objects.exclude(estado='BORRADOR') if not incluir_borradores else Factura.objects.all()
    return (qs.filter(fecha_emision__range=(d1, d2))
            .select_related('cliente')
            .prefetch_related('lineas', 'pagos', 'consumos'))


# ------------------------------------------------------------ menú reportes --

@grupo_requerido('reportes')
def menu(request):
    _d1, _d2, mes, anio, _nombre = _mes_anio(request)
    return render(request, 'reportes/menu.html', {
        'mes': mes, 'anio': anio, 'meses': NominaMensual.MESES,
    })


# ------------------------------------------------------------ ventas ----------

@grupo_requerido('reportes')
def ventas_pdf(request):
    d1, d2, mes, anio, nombre_mes = _mes_anio(request)
    facturas = _facturas_del_periodo(d1, d2).annotate(
        total=Sum('lineas__total'))
    df = pd.DataFrame(list(facturas.values('cliente__nombre', 'total')))
    por_cliente = []
    if not df.empty:
        g = df.groupby('cliente__nombre')['total'].sum().sort_values(ascending=False)
        por_cliente = [(n, float(v)) for n, v in g.items()]
    total_periodo = sum((f.total_general for f in facturas), 0)
    contexto = {
        'titulo': 'REPORTE MENSUAL DE VENTAS / FACTURACIÓN',
        'periodo': f'{nombre_mes.capitalize()} {anio}',
        'facturas': facturas,
        'por_cliente': por_cliente,
        'total_periodo': total_periodo,
        'numero_letras': numero_a_letras(total_periodo),
    }
    return renderizar_pdf(request, 'reportes/pdf_ventas.html', contexto,
                          f'Reporte_Ventas_{anio}_{mes:02d}.pdf')


@grupo_requerido('reportes')
def ventas_csv(request):
    d1, d2, mes, anio, _n = _mes_anio(request)
    respuesta = HttpResponse(content_type='text/csv; charset=utf-8')
    respuesta['Content-Disposition'] = f'attachment; filename="ventas_{anio}_{mes:02d}.csv"'
    writer = csv.writer(respuesta, delimiter=';')
    writer.writerow(['N°', 'Fecha', 'Cliente', 'Concepto', 'Lugar', 'Estado',
                     'Total (FCFA)', 'Pagado (FCFA)', 'Saldo (FCFA)'])
    for f in _facturas_del_periodo(d1, d2):
        writer.writerow([f.numero, f.fecha_emision, f.cliente.nombre, f.concepto,
                         f.lugar, f.titulo_estado, f.total_general, f.total_pagado,
                         f.saldo])
    return respuesta


# ------------------------------------------------------------ consumo ---------

@grupo_requerido('reportes')
def consumo_pdf(request):
    d1, d2, mes, anio, nombre_mes = _mes_anio(request)
    consumos = (ConsumoEvento.objects
                .filter(factura__fecha_emision__range=(d1, d2))
                .select_related('insumo', 'factura', 'factura__cliente'))
    df = pd.DataFrame(list(consumos.values(
        'insumo__nombre', 'insumo__categoria', 'insumo__unidad', 'cantidad', 'costo')))
    por_insumo = []
    if not df.empty:
        g = (df.groupby(['insumo__nombre', 'insumo__categoria', 'insumo__unidad'], as_index=False)
             .agg({'cantidad': 'sum', 'costo': 'sum'})
             .sort_values(['insumo__categoria', 'insumo__nombre']))
        por_insumo = [
            {'nombre': r[0], 'categoria': r[1], 'unidad': r[2],
             'cantidad': round(float(r[3]), 2), 'costo': round(float(r[4]), 0)}
            for r in g.itertuples(index=False)
        ]
        # comparativa de proteínas (%)
        prot = df[df['insumo__categoria'] == 'PROTEINA'].groupby('insumo__nombre')['cantidad'].sum()
        total_prot = float(prot.sum()) or 1
        comparativa = [(n, round(float(v), 1), round(100 * float(v) / total_prot, 1))
                       for n, v in prot.sort_values(ascending=False).items()]
    else:
        comparativa = []
    contexto = {
        'titulo': 'REPORTE DE CONSUMO DE INSUMOS',
        'periodo': f'{nombre_mes.capitalize()} {anio}',
        'por_insumo': por_insumo,
        'comparativa': comparativa,
        'total_costo': round(float(df['costo'].sum() if not df.empty else 0), 0),
        'eventos': consumos.values('factura').distinct().count(),
    }
    return renderizar_pdf(request, 'reportes/pdf_consumo.html', contexto,
                          f'Reporte_Consumo_{anio}_{mes:02d}.pdf')


@grupo_requerido('reportes')
def consumo_csv(request):
    d1, d2, mes, anio, _n = _mes_anio(request)
    respuesta = HttpResponse(content_type='text/csv; charset=utf-8')
    respuesta['Content-Disposition'] = f'attachment; filename="consumo_{anio}_{mes:02d}.csv"'
    writer = csv.writer(respuesta, delimiter=';')
    writer.writerow(['Factura', 'Cliente', 'Insumo', 'Categoría', 'Cantidad',
                     'Unidad', 'Costo (FCFA)'])
    for c in (ConsumoEvento.objects.filter(factura__fecha_emision__range=(d1, d2))
              .select_related('factura', 'factura__cliente', 'insumo')
              .order_by('factura__numero', 'insumo__nombre')):
        writer.writerow([c.factura.numero, c.factura.cliente.nombre, c.insumo.nombre,
                         c.insumo.get_categoria_display(), c.cantidad,
                         c.insumo.unidad, c.costo])
    return respuesta


# ------------------------------------------------------------ rentabilidad ----

@grupo_requerido('reportes')
def rentabilidad_pdf(request):
    d1, d2, mes, anio, nombre_mes = _mes_anio(request)
    facturas = _facturas_del_periodo(d1, d2)
    filas = []
    for f in facturas:
        costo = f.costo_insumos
        margen = f.total_general - costo
        pct = round(100 * margen / f.total_general, 1) if f.total_general else 0
        filas.append({'factura': f, 'ingreso': f.total_general, 'costo': costo,
                      'margen': margen, 'pct': pct})
    total_ingreso = sum(x['ingreso'] for x in filas)
    total_costo = sum(x['costo'] for x in filas)
    contexto = {
        'titulo': 'REPORTE DE RENTABILIDAD POR EVENTO',
        'periodo': f'{nombre_mes.capitalize()} {anio}',
        'filas': filas,
        'total_ingreso': total_ingreso,
        'total_costo': total_costo,
        'total_margen': total_ingreso - total_costo,
        'pct_margen': round(100 * (total_ingreso - total_costo) / total_ingreso, 1)
        if total_ingreso else 0,
    }
    return renderizar_pdf(request, 'reportes/pdf_rentabilidad.html', contexto,
                          f'Reporte_Rentabilidad_{anio}_{mes:02d}.pdf')


# ------------------------------------------------------------ nómina ----------

@grupo_requerido('reportes')
def nomina_pdf(request):
    d1, d2, mes, anio, nombre_mes = _mes_anio(request)
    mensual = (NominaMensual.objects.filter(mes=mes, anio=anio)
               .prefetch_related('lineas').first())
    nominas_evento = NominaEvento.objects.filter(
        factura__fecha_emision__range=(d1, d2)
    ).select_related('factura__cliente').prefetch_related('lineas')
    total_fijo = mensual.total_neto if mensual else 0
    total_eventos = sum(n.total_pagar for n in nominas_evento)
    contexto = {
        'titulo': 'REPORTE CONSOLIDADO DE NÓMINA (FIJA + CATERING)',
        'periodo': f'{nombre_mes.capitalize()} {anio}',
        'mensual': mensual,
        'nominas_evento': nominas_evento,
        'total_fijo': total_fijo,
        'total_eventos': total_eventos,
        'total_general': total_fijo + total_eventos,
    }
    return renderizar_pdf(request, 'reportes/pdf_nomina.html', contexto,
                          f'Reporte_Nomina_{anio}_{mes:02d}.pdf')
