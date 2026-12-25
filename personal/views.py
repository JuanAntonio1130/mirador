"""Vistas de personal: empleados, nómina mensual y nómina por evento."""
import csv

from django.contrib import messages
from django.db import transaction
from django.db.models.deletion import ProtectedError
from django.db.models import Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from core.perms import grupo_requerido
from personal.forms import (EmpleadoForm, NominaEventoForm, NominaEventoFormSet,
                            NominaMensualForm, NominaMensualFormSet,
                            crear_formset_nomina_mensual)
from personal.models import (Empleado, LineaNominaMensual, NominaEvento,
                             NominaMensual)


# ----------------------------------------------------------------- empleados --

@grupo_requerido('personal')
def empleados(request):
    qs = Empleado.objects.all()
    q = request.GET.get('q', '').strip()
    if q:
        qs = qs.filter(Q(nombre__icontains=q) | Q(cedula__icontains=q) |
                       Q(cargo__icontains=q))
    if request.headers.get('HX-Request'):
        return render(request, 'personal/_tabla_empleados.html', {'empleados': qs})
    return render(request, 'personal/empleados.html', {'empleados': qs, 'q': q})


@grupo_requerido('personal')
def empleado_crear(request):
    return _empleado_form(request, None)


@grupo_requerido('personal')
def empleado_editar(request, pk):
    return _empleado_form(request, get_object_or_404(Empleado, pk=pk))


@grupo_requerido('personal')
@require_POST
def empleado_eliminar(request, pk):
    empleado = get_object_or_404(Empleado, pk=pk)
    try:
        empleado.delete()
    except ProtectedError:
        messages.error(request, 'No se puede eliminar: el empleado aparece en una nómina.')
    else:
        messages.success(request, f'Empleado "{empleado.nombre}" eliminado.')
    return redirect('personal:empleados')


def _empleado_form(request, instancia):
    form = EmpleadoForm(instance=instancia)
    if request.method == 'POST':
        form = EmpleadoForm(request.POST, instance=instancia)
        if form.is_valid():
            obj = form.save()
            messages.success(request, f'Empleado "{obj.nombre}" guardado.')
            return redirect('personal:empleados')
    return render(request, 'personal/empleado_form.html',
                  {'form': form, 'objeto': instancia})


@grupo_requerido('personal')
def empleados_csv(request):
    respuesta = HttpResponse(content_type='text/csv; charset=utf-8')
    respuesta['Content-Disposition'] = 'attachment; filename="empleados.csv"'
    writer = csv.writer(respuesta, delimiter=';')
    writer.writerow(['Nombre', 'Cédula', 'Cargo', 'Salario base', 'Tarifa/día',
                     'Teléfono', 'Activo'])
    for e in Empleado.objects.all():
        writer.writerow([e.nombre, e.cedula, e.cargo_mostrar, e.salario_base,
                         e.tarifa_dia, e.telefono, 'Sí' if e.activo else 'No'])
    return respuesta


# ------------------------------------------------------------ nómina mensual --

@grupo_requerido('personal')
def nominas_mensuales(request):
    return render(request, 'personal/nominas_mensuales.html',
                  {'nominas': NominaMensual.objects.prefetch_related('lineas')})


@grupo_requerido('personal')
def nomina_mensual_crear(request):
    return _nomina_mensual_form(request, None)


@grupo_requerido('personal')
def nomina_mensual_editar(request, pk):
    return _nomina_mensual_form(request, get_object_or_404(NominaMensual, pk=pk))


def _nomina_mensual_form(request, instancia):
    if instancia and instancia.estado == 'CERRADA':
        messages.error(request, 'Reabra la nómina antes de editarla.')
        return redirect('personal:nomina_mensual_detalle', pk=instancia.pk)

    form = NominaMensualForm(instance=instancia)
    empleados_activos = list(Empleado.objects.filter(activo=True)) if not instancia else []
    initial = [
        {'empleado': empleado.pk, 'salario_base': empleado.salario_base}
        for empleado in empleados_activos
    ]
    formset_class = crear_formset_nomina_mensual(extra=len(empleados_activos))
    formset = formset_class(instance=instancia, initial=initial)
    if request.method == 'POST':
        form = NominaMensualForm(request.POST, instance=instancia)
        formset = NominaMensualFormSet(request.POST, instance=instancia)
        if form.is_valid() and formset.is_valid():
            with transaction.atomic():
                nomina = form.save()
                formset.instance = nomina
                formset.save()
            messages.success(request, f'{nomina} guardada.')
            return redirect('personal:nomina_mensual_detalle', pk=nomina.pk)
    return render(request, 'personal/nomina_mensual_form.html',
                  {'form': form, 'formset': formset, 'objeto': instancia})


@grupo_requerido('personal')
def nomina_mensual_detalle(request, pk):
    nomina = get_object_or_404(
        NominaMensual.objects.prefetch_related('lineas', 'lineas__empleado'),
        pk=pk
    )
    return render(request, 'personal/nomina_mensual_detalle.html',
                  {
                      'nomina': nomina,
                      'hay_salarios_sin_base': any(
                          linea.salario_base == 0 and linea.empleado.salario_base > 0
                          for linea in nomina.lineas.all()
                      ),
                  })


@grupo_requerido('personal')
@require_POST
def nomina_mensual_rellenar_salarios(request, pk):
    nomina = get_object_or_404(NominaMensual, pk=pk)
    if nomina.estado == 'CERRADA':
        messages.error(request, 'Reabra la nómina antes de actualizar sus salarios.')
        return redirect('personal:nomina_mensual_detalle', pk=nomina.pk)

    lineas = list(
        nomina.lineas.filter(salario_base=0).select_related('empleado')
    )
    actualizar = []
    for linea in lineas:
        if linea.empleado.salario_base > 0:
            linea.salario_base = linea.empleado.salario_base
            actualizar.append(linea)
    if actualizar:
        with transaction.atomic():
            LineaNominaMensual.objects.bulk_update(actualizar, ['salario_base'])
        messages.success(
            request,
            f'Se copiaron los salarios actuales a {len(actualizar)} línea(s) en cero.'
        )
    else:
        messages.info(request, 'No hay salarios en cero que actualizar.')
    return redirect('personal:nomina_mensual_detalle', pk=nomina.pk)


@grupo_requerido('personal')
@require_POST
def nomina_mensual_cambiar_estado(request, pk):
    nomina = get_object_or_404(NominaMensual, pk=pk)
    nomina.estado = 'BORRADOR' if nomina.estado == 'CERRADA' else 'CERRADA'
    nomina.save(update_fields=['estado'])
    mensaje = 'Nómina reabierta.' if nomina.estado == 'BORRADOR' else 'Nómina cerrada.'
    messages.success(request, mensaje)
    return redirect('personal:nomina_mensual_detalle', pk=nomina.pk)


# --------------------------------------------------------------- nómina evento --

@grupo_requerido('personal')
def nominas_evento(request):
    return render(request, 'personal/nominas_evento.html',
                  {'nominas': NominaEvento.objects
                   .select_related('factura', 'factura__cliente')
                   .prefetch_related('lineas')})


@grupo_requerido('personal')
def nomina_evento_crear(request):
    return _nomina_evento_form(request, None)


@grupo_requerido('personal')
def nomina_evento_editar(request, pk):
    return _nomina_evento_form(request, get_object_or_404(NominaEvento, pk=pk))


def _nomina_evento_form(request, instancia):
    form = NominaEventoForm(instance=instancia)
    formset = NominaEventoFormSet(instance=instancia)
    if request.method == 'POST':
        form = NominaEventoForm(request.POST, instance=instancia)
        formset = NominaEventoFormSet(request.POST, instance=instancia)
        if form.is_valid() and formset.is_valid():
            with transaction.atomic():
                nomina = form.save()
                formset.instance = nomina
                formset.save()
            messages.success(request, f'{nomina} guardada.')
            return redirect('personal:nomina_evento_detalle', pk=nomina.pk)
    return render(request, 'personal/nomina_evento_form.html',
                  {
                      'form': form,
                      'formset': formset,
                      'objeto': instancia,
                      'tarifas_empleados': {
                          str(pk): str(tarifa)
                          for pk, tarifa in Empleado.objects.values_list(
                              'pk', 'tarifa_dia'
                          )
                      },
                  })


@grupo_requerido('personal')
def nomina_evento_detalle(request, pk):
    return render(request, 'personal/nomina_evento_detalle.html',
                  {'nomina': get_object_or_404(
                      NominaEvento.objects.select_related(
                          'factura', 'factura__cliente'
                      ).prefetch_related('lineas', 'lineas__empleado'),
                      pk=pk
                  )})
