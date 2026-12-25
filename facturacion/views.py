"""Vistas de facturación: CRUD de facturas/proformas, pagos, PDF y acciones."""
import csv
import datetime as dt

from django.contrib import messages
from django.db import transaction
from django.db.models import Q, Sum
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from clientes.models import Cliente
from core.perms import grupo_requerido
from facturacion.forms import FacturaForm, LineaFormSet, PagoForm
from facturacion.models import Factura
from inventario.models import Menu
from inventario.services import (recalcular_consumo_factura,
                                 suspender_recalculo_consumo)


def _filtros(request, qs):
    estado = request.GET.get('estado', '')
    cliente = request.GET.get('cliente', '')
    q = request.GET.get('q', '').strip()
    if estado:
        qs = qs.filter(estado=estado)
    if cliente:
        qs = qs.filter(cliente_id=cliente)
    if q:
        qs = qs.filter(Q(concepto__icontains=q) | Q(cliente__nombre__icontains=q))
    return qs, {'estado': estado, 'cliente': cliente, 'q': q}


@grupo_requerido('facturacion')
def lista(request):
    qs, filtros = _filtros(
        request,
        Factura.objects.select_related('cliente').prefetch_related('lineas', 'pagos')
    )
    if request.headers.get('HX-Request'):
        return render(request, 'facturacion/_tabla.html',
                      {'facturas': qs, 'filtros': filtros})
    return render(request, 'facturacion/lista.html', {
        'facturas': qs,
        'filtros': filtros,
        'clientes': Cliente.objects.all(),
        'totales': {
            'general': qs.aggregate(t=Sum('lineas__total'))['t'] or 0,
            'cobrado': qs.aggregate(t=Sum('pagos__monto'))['t'] or 0,
        },
    })


@grupo_requerido('facturacion')
def crear(request):
    return _form(request, None)


@grupo_requerido('facturacion')
def editar(request, pk):
    return _form(request, get_object_or_404(Factura, pk=pk))


def _form(request, instancia):
    """Factura + líneas (formset). Al guardar se recalcula el consumo."""
    form = FacturaForm(instance=instancia)
    formset = LineaFormSet(instance=instancia)
    if request.method == 'POST':
        form = FacturaForm(request.POST, instance=instancia)
        formset = LineaFormSet(request.POST, instance=instancia)
        if form.is_valid() and formset.is_valid():
            with transaction.atomic():
                factura = form.save()
                formset.instance = factura
                with suspender_recalculo_consumo():
                    formset.save()
                recalcular_consumo_factura(factura)
            messages.success(request, f'Factura N° {factura.numero:03d} guardada. '
                                      'Consumo de insumos calculado.')
            return redirect('facturacion:detalle', pk=factura.pk)
    return render(request, 'facturacion/form.html', {
        'form': form, 'formset': formset, 'objeto': instancia,
        'menus_json': [(m.id, str(m.precio_comensal)) for m in
                       Menu.objects.filter(activo=True)],
    })


@grupo_requerido('facturacion')
def detalle(request, pk):
    factura = get_object_or_404(
        Factura.objects.select_related('cliente').prefetch_related(
            'lineas', 'lineas__menu', 'pagos', 'consumos',
            'nominas_evento', 'nominas_evento__lineas'
        ),
        pk=pk
    )
    return render(request, 'facturacion/detalle.html', {'factura': factura})


@grupo_requerido('facturacion')
@require_POST
def convertir_final(request, pk):
    factura = get_object_or_404(Factura, pk=pk)
    factura.convertir_a_final()
    messages.success(request, f'Factura N° {factura.numero:03d} convertida a '
                              'FACTURA FINAL.')
    return redirect('facturacion:detalle', pk=factura.pk)


@grupo_requerido('facturacion')
def registrar_pago(request, pk):
    factura = get_object_or_404(Factura, pk=pk)
    form = PagoForm(initial={'monto': factura.saldo})
    if request.method == 'POST':
        form = PagoForm(request.POST)
        if form.is_valid():
            pago = form.save(commit=False)
            pago.factura = factura
            if pago.monto > factura.saldo:
                messages.error(request, 'El monto supera el saldo pendiente.')
            else:
                pago.save()
                factura.marcar_pagada_si_saldo_cero()
                messages.success(request, 'Pago registrado.')
            return redirect('facturacion:detalle', pk=factura.pk)
    return render(request, 'facturacion/pago_form.html',
                  {'form': form, 'factura': factura})


@grupo_requerido('facturacion')
@require_POST
def duplicar(request, pk):
    origen = get_object_or_404(Factura, pk=pk)
    copia = origen.duplicar()
    messages.success(request, f'Evento duplicado como borrador N° {copia.numero:03d}.')
    return redirect('facturacion:editar', pk=copia.pk)


@grupo_requerido('facturacion')
@require_POST
def borrar(request, pk):
    factura = get_object_or_404(Factura, pk=pk)
    if factura.estado == 'PAGADA':
        messages.error(request, 'No se puede eliminar una factura pagada.')
        return redirect('facturacion:detalle', pk=factura.pk)
    with suspender_recalculo_consumo():
        factura.delete()
    messages.info(request, 'Documento eliminado.')
    return redirect('facturacion:lista')


@grupo_requerido('facturacion')
@require_POST
def crear_desde_estimacion(request):
    """Crea una proforma borrador a partir del estimador (POST con parámetros)."""
    try:
        cliente_id = int(request.POST['cliente'])
        comensales = int(request.POST['comensales'])
        dias = int(request.POST['dias'])
        fecha_inicio = dt.date.fromisoformat(request.POST['fecha_inicio'])
        menu_ids = [int(x) for x in request.POST.getlist('menus')]
    except (KeyError, ValueError):
        messages.error(request, 'Datos de estimación incompletos.')
        return redirect('analisis:estimador')
    if comensales < 1 or dias < 1:
        messages.error(request, 'Indique al menos un comensal y un día.')
        return redirect('analisis:estimador')
    cliente = get_object_or_404(Cliente, pk=cliente_id)
    from inventario.models import Menu
    menus = {m.id: m for m in Menu.objects.filter(id__in=menu_ids, activo=True)}
    if not menus:
        messages.error(request, 'Seleccione al menos un menú.')
        return redirect('analisis:estimador')
    with transaction.atomic():
        factura = Factura.objects.create(
            cliente=cliente,
            concepto=' y '.join(m.nombre.upper() for m in menus.values()).upper(),
            lugar=request.POST.get('lugar', 'Bata') or 'Bata',
            estado='BORRADOR', fecha_emision=timezone.localdate())
        Linea = factura.lineas.model
        with suspender_recalculo_consumo():
            for offset in range(dias):
                for menu in menus.values():
                    Linea.objects.create(
                        factura=factura, fecha=fecha_inicio + dt.timedelta(days=offset),
                        comensales=comensales, menu=menu,
                        precio=menu.precio_comensal)
        recalcular_consumo_factura(factura)
    messages.success(request, f'Proforma N° {factura.numero:03d} creada desde la '
                              'estimación (consumo calculado).')
    return redirect('facturacion:editar', pk=factura.pk)


@grupo_requerido('facturacion')
def exportar_csv(request):
    respuesta = HttpResponse(content_type='text/csv; charset=utf-8')
    respuesta['Content-Disposition'] = 'attachment; filename="facturas.csv"'
    writer = csv.writer(respuesta, delimiter=';')
    writer.writerow(['N°', 'Fecha emisión', 'Cliente', 'Concepto', 'Lugar', 'Estado',
                     'Días', 'Total (FCFA)', 'Pagado (FCFA)', 'Saldo (FCFA)'])
    qs, _ = _filtros(request, Factura.objects.select_related('cliente'))
    for f in qs:
        writer.writerow([f.numero, f.fecha_emision, f.cliente.nombre, f.concepto,
                         f.lugar, f.titulo_estado, f.num_dias, f.total_general,
                         f.total_pagado, f.saldo])
    return respuesta
