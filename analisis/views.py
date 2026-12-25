"""Dashboard analítico, estimaciones inteligentes y lista de compras.

Usa pandas/NumPy para los agregados y la proyección de tendencia.
"""
import datetime as dt

import pandas as pd
from django.shortcuts import render
from django.utils import timezone
from django.db.models import Sum

from clientes.models import Cliente
from core.models import Empresa
from core.perms import grupo_requerido
from core.utils import numero_a_letras
from facturacion.models import Factura, LineaFactura, Pago
from inventario.models import ConsumoEvento, Menu, RecetaDetalle
from inventario.services import estimar_evento, tendencia_mensual


def _rango_por_defecto():
    hoy = timezone.localdate()
    hace_6_meses = (hoy - dt.timedelta(days=183)).replace(day=1)
    return hace_6_meses, hoy


def _contexto_filtros(request):
    desde, hasta = _rango_por_defecto()
    desde_s = request.GET.get('desde') or desde.isoformat()
    hasta_s = request.GET.get('hasta') or hasta.isoformat()
    cliente = request.GET.get('cliente', '')
    menu = request.GET.get('menu', '')
    try:
        d1 = dt.date.fromisoformat(desde_s)
        d2 = dt.date.fromisoformat(hasta_s)
    except ValueError:
        d1, d2 = desde, hasta
    return d1, d2, cliente, menu, {'desde': desde_s, 'hasta': hasta_s,
                                   'cliente': cliente, 'menu': menu}


@grupo_requerido('analisis')
def dashboard(request):
    """Dashboard con 4 gráficos (Chart.js) y KPIs, filtrable."""
    d1, d2, cliente_id, menu_id, filtros = _contexto_filtros(request)

    facturas = Factura.objects.exclude(estado='BORRADOR').filter(
        fecha_emision__range=(d1, d2))
    if cliente_id:
        facturas = facturas.filter(cliente_id=cliente_id)
    if menu_id:
        facturas = facturas.filter(lineas__menu_id=menu_id).distinct()

    # --- KPIs ---------------------------------------------------------------
    factura_ids = list(facturas.order_by().values_list('pk', flat=True).distinct())
    facturas_base = Factura.objects.filter(pk__in=factura_ids)
    lineas = LineaFactura.objects.filter(factura_id__in=factura_ids)
    consumos_eventos = ConsumoEvento.objects.filter(factura_id__in=factura_ids)
    facturado = lineas.aggregate(total=Sum('total'))['total'] or 0
    cobrado = Pago.objects.filter(factura_id__in=factura_ids).aggregate(
        total=Sum('monto'))['total'] or 0
    costo_insumos = consumos_eventos.aggregate(total=Sum('costo'))['total'] or 0
    kpis = {
        'eventos': len(factura_ids),
        'facturado': facturado,
        'cobrado': cobrado,
        'pendiente': facturado - cobrado,
        'costo_insumos': costo_insumos,
        'margen': (facturado - costo_insumos) if facturado else 0,
    }

    # --- Gráfico 1: proteínas ----------------------------------------------
    consumos = (consumos_eventos.filter(insumo__categoria='PROTEINA')
                .values('insumo__nombre', 'cantidad', 'costo'))
    dfp = pd.DataFrame(consumos)
    proteinas = {'labels': [], 'kg': [], 'costo': [], 'pct': []}
    if not dfp.empty:
        g = dfp.groupby('insumo__nombre', as_index=False)['cantidad'].sum()
        g = g.sort_values('cantidad', ascending=False)
        total_kg = g['cantidad'].sum() or 1
        for r in g.itertuples():
            proteinas['labels'].append(r.insumo__nombre)
            proteinas['kg'].append(round(float(r.cantidad), 1))
            proteinas['pct'].append(round(100 * float(r.cantidad) / float(total_kg), 1))
        costo_prot = dfp.groupby('insumo__nombre', as_index=False)['costo'].sum()
        proteinas['costo'] = [round(float(x), 0) for x in costo_prot['costo']]

    # --- Gráfico 2: ingresos vs costos por mes + tendencia (regresión) ------
    dfi = pd.DataFrame(list(lineas.values(
        'factura__fecha_emision', 'total'
    )))
    ingresos_mensuales = {'labels': [], 'ingresos': [], 'costos': [], 'proyeccion': None}
    if not dfi.empty:
        dfi['mes'] = pd.to_datetime(dfi['factura__fecha_emision']).dt.to_period('M')
        g_i = dfi.groupby('mes')['total'].sum()
        dfc = pd.DataFrame(list(
            consumos_eventos
            .values('factura__fecha_emision', 'costo')))
        g_c = (dfc.assign(mes=pd.to_datetime(dfc['factura__fecha_emision']).dt.to_period('M'))
               .groupby('mes')['costo'].sum() if not dfc.empty else pd.Series(dtype=float))
        for m in sorted(set(g_i.index) | set(g_c.index)):
            ingresos_mensuales['labels'].append(str(m))
            ingresos_mensuales['ingresos'].append(float(g_i.get(m, 0)))
            ingresos_mensuales['costos'].append(float(g_c.get(m, 0)))
        if len(ingresos_mensuales['ingresos']) >= 2:
            proy = tendencia_mensual(ingresos_mensuales['ingresos'])
            ingresos_mensuales['proyeccion'] = round(proy['proyeccion'], 0)

    # --- Gráfico 3: menús más solicitados y clientes top --------------------
    dfm = pd.DataFrame(list(lineas.values('menu__nombre', 'total')))
    menus_ranking = {'labels': [], 'valores': []}
    if not dfm.empty:
        g = dfm.groupby('menu__nombre')['total'].sum().sort_values(ascending=False)
        menus_ranking['labels'] = [str(x) for x in g.index]
        menus_ranking['valores'] = [round(float(v)) for v in g.values]

    dfc2 = pd.DataFrame(list(facturas_base.values(
        'cliente__nombre', 'lineas__total'
    )))
    clientes_ranking = {'labels': [], 'valores': []}
    if not dfc2.empty:
        g = (dfc2.groupby('cliente__nombre')['lineas__total'].sum()
             .sort_values(ascending=False).head(8))
        clientes_ranking['labels'] = [str(x) for x in g.index]
        clientes_ranking['valores'] = [round(float(v)) for v in g.values]

    # --- Gráfico 4: consumo acumulado por día -------------------------------
    recetas = list(RecetaDetalle.objects.values(
        'menu_id', 'insumo_id', 'cantidad', 'insumo__costo_unitario'))
    dfl = pd.DataFrame(list(lineas.values('fecha', 'comensales', 'menu_id')))
    consumo_diario = {'labels': [], 'acumulado': []}
    if not dfl.empty and recetas:
        dfr = pd.DataFrame(recetas)
        dfr['cantidad'] = pd.to_numeric(dfr['cantidad'])
        dfr['costo_unitario'] = pd.to_numeric(dfr['insumo__costo_unitario'])
        merged = dfl.merge(dfr, on='menu_id', how='inner')
        merged['costo_total'] = (merged['cantidad'] * merged['comensales'] *
                                 merged['costo_unitario'])
        por_dia = merged.groupby('fecha')['costo_total'].sum().sort_index()
        acumulado = por_dia.cumsum()
        consumo_diario['labels'] = [pd.Timestamp(f).strftime('%d/%m/%Y')
                                    for f in acumulado.index]
        consumo_diario['acumulado'] = [round(float(v)) for v in acumulado.values]

    datos = {
        'proteinas': proteinas,
        'ingresos': ingresos_mensuales,
        'menus': menus_ranking,
        'clientes': clientes_ranking,
        'acumulado': consumo_diario,
    }
    contexto = {
        'datos': datos,
        'kpis': kpis,
        'filtros': filtros,
        'clientes': Cliente.objects.all(),
        'menus': Menu.objects.all(),
    }
    return render(request, 'analisis/dashboard.html', contexto)


@grupo_requerido('analisis')
def estimador(request):
    """Estimación de insumos/costos/precio para un nuevo evento."""
    empresa = Empresa.get_solo()
    resultado = None
    error = None
    if request.method == 'POST':
        try:
            comensales = int(request.POST.get('comensales', 0))
            dias = int(request.POST.get('dias', 1))
        except ValueError:
            comensales, dias = 0, 1
        menu_ids = request.POST.getlist('menus')
        menus = list(Menu.objects.filter(id__in=menu_ids, activo=True))
        if comensales < 1 or dias < 1:
            error = 'Indique al menos un comensal y un día.'
        elif not menus:
            error = 'Seleccione al menos un menú activo.'
        else:
            resultado = estimar_evento(comensales, dias, menus,
                                       margen=empresa.margen_sugerido)
            resultado['importe_letras'] = numero_a_letras(resultado['ingreso_total'])
            resultado['fecha_inicio'] = request.POST.get('fecha_inicio', '')
            resultado['lugar'] = request.POST.get('lugar', 'Bata')
            resultado['cliente_id'] = request.POST.get('cliente', '')
    return render(request, 'analisis/estimador.html', {
        'resultado': resultado,
        'error': error,
        'clientes': Cliente.objects.filter(activo=True),
        'menus': Menu.objects.filter(activo=True),
        'margen': empresa.margen_sugerido,
    })
