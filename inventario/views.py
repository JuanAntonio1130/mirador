"""Vistas de insumos, menús con recetas y consumos por evento."""
import csv

from django.contrib import messages
from django.db import transaction
from django.db.models import Q, Sum
from django.db.models.deletion import ProtectedError
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from core.perms import grupo_requerido
from inventario.forms import InsumoForm, MenuForm, RecetaFormSet
from inventario.models import ConsumoEvento, Insumo, Menu
from inventario.services import recalcular_consumo_factura


# ------------------------------------------------------------------ insumos --

@grupo_requerido('inventario')
def insumos(request):
    qs = Insumo.objects.all()
    q = request.GET.get('q', '').strip()
    if q:
        qs = qs.filter(Q(nombre__icontains=q) | Q(categoria__icontains=q))
    if request.headers.get('HX-Request'):
        return render(request, 'inventario/_tabla_insumos.html', {'insumos': qs, 'q': q})
    return render(request, 'inventario/insumos.html', {'insumos': qs, 'q': q})


@grupo_requerido('inventario')
def insumo_crear(request):
    return _insumo_form(request, None)


@grupo_requerido('inventario')
def insumo_editar(request, pk):
    return _insumo_form(request, get_object_or_404(Insumo, pk=pk))


@grupo_requerido('inventario')
@require_POST
def insumo_eliminar(request, pk):
    insumo = get_object_or_404(Insumo, pk=pk)
    if insumo.recetas.exists() or insumo.consumos.exists():
        messages.error(
            request,
            'No se puede eliminar: el insumo aparece en recetas o consumos históricos.'
        )
    else:
        try:
            insumo.delete()
        except ProtectedError:
            messages.error(request, 'No se puede eliminar: el insumo está siendo utilizado.')
        else:
            messages.success(request, f'Insumo "{insumo.nombre}" eliminado.')
    return redirect('inventario:insumos')


def _insumo_form(request, instancia):
    form = InsumoForm(instance=instancia)
    if request.method == 'POST':
        form = InsumoForm(request.POST, instance=instancia)
        if form.is_valid():
            obj = form.save()
            messages.success(request, f'Insumo "{obj.nombre}" guardado.')
            return redirect('inventario:insumos')
    return render(request, 'inventario/insumo_form.html',
                  {'form': form, 'objeto': instancia})


@grupo_requerido('inventario')
def insumos_csv(request):
    respuesta = HttpResponse(content_type='text/csv; charset=utf-8')
    respuesta['Content-Disposition'] = 'attachment; filename="insumos.csv"'
    writer = csv.writer(respuesta, delimiter=';')
    writer.writerow(['Nombre', 'Categoría', 'Unidad', 'Costo unitario (FCFA)', 'Activo'])
    for i in Insumo.objects.all():
        writer.writerow([i.nombre, i.get_categoria_display(), i.unidad,
                         i.costo_unitario, 'Sí' if i.activo else 'No'])
    return respuesta


# --------------------------------------------------------------------- menús --

@grupo_requerido('inventario')
def menus(request):
    return render(request, 'inventario/menus.html', {
        'menus': Menu.objects.all(),
    })


@grupo_requerido('inventario')
def menu_crear(request):
    return _menu_form(request, None)


@grupo_requerido('inventario')
def menu_editar(request, pk):
    return _menu_form(request, get_object_or_404(Menu, pk=pk))


@grupo_requerido('inventario')
@require_POST
def menu_eliminar(request, pk):
    menu = get_object_or_404(Menu, pk=pk)
    if menu.lineas.exists():
        messages.error(request, 'No se puede eliminar: el menú aparece en facturas.')
    else:
        menu.delete()
        messages.success(
            request, f'Menú "{menu.nombre}" y su receta eliminados.'
        )
    return redirect('inventario:menus')


def _menu_form(request, instancia):
    """Menú + receta por comensal (formset)."""
    form = MenuForm(instance=instancia)
    formset = RecetaFormSet(instance=instancia)
    if request.method == 'POST':
        form = MenuForm(request.POST, instance=instancia)
        formset = RecetaFormSet(request.POST, instance=instancia)
        if form.is_valid() and formset.is_valid():
            with transaction.atomic():
                menu = form.save()
                formset.instance = menu
                formset.save()
            messages.success(request, f'Menú "{menu.nombre}" guardado con su receta.')
            return redirect('inventario:menus')
    return render(request, 'inventario/menu_form.html',
                  {'form': form, 'formset': formset, 'objeto': instancia})


# ------------------------------------------------------------------- consumos --

@grupo_requerido('inventario')
def consumo_evento(request, factura_id):
    """Consumo calculado de un evento concreto con botón de recálculo."""
    from facturacion.models import Factura
    factura = get_object_or_404(Factura, pk=factura_id)
    consumos = factura.consumos.select_related('insumo').order_by('insumo__categoria',
                                                                  'insumo__nombre')
    if request.method == 'POST':
        recalcular_consumo_factura(factura)
        messages.success(request, 'Consumo recalculado con las recetas actuales.')
        return redirect('inventario:consumo_evento', factura_id=factura.id)
    total_costo = consumos.aggregate(t=Sum('costo'))['t'] or 0
    return render(request, 'inventario/consumo_evento.html',
                  {'factura': factura, 'consumos': consumos, 'total_costo': total_costo})


@grupo_requerido('inventario')
def consumos_csv(request):
    """Historial de consumo por evento/cliente/mes."""
    respuesta = HttpResponse(content_type='text/csv; charset=utf-8')
    respuesta['Content-Disposition'] = 'attachment; filename="consumo_eventos.csv"'
    writer = csv.writer(respuesta, delimiter=';')
    writer.writerow(['Factura N°', 'Fecha emisión', 'Cliente', 'Evento', 'Insumo',
                     'Categoría', 'Cantidad', 'Unidad', 'Costo (FCFA)'])
    for c in (ConsumoEvento.objects.select_related('factura', 'insumo')
              .order_by('-factura__fecha_emision', 'insumo__nombre')):
        writer.writerow([
            f'N° {c.factura.numero:03d}', c.factura.fecha_emision, c.factura.cliente.nombre,
            c.factura.concepto, c.insumo.nombre, c.insumo.get_categoria_display(),
            c.cantidad, c.insumo.unidad, c.costo])
    return respuesta
