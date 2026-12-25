"""Vistas de clientes con búsqueda HTMX."""
from django.contrib import messages
from django.db.models.deletion import ProtectedError
from django.shortcuts import redirect, render, get_object_or_404
from django.urls import reverse
from django.views.decorators.http import require_POST

from clientes.models import Cliente
from core.perms import grupo_requerido


def _tabla(request, qs):
    return render(request, 'clientes/_tabla.html', {'clientes': qs})


@grupo_requerido('clientes')
def lista(request):
    qs = Cliente.objects.all()
    q = request.GET.get('q', '').strip()
    if q:
        qs = qs.filter(nombre__icontains=q) | qs.filter(nif__icontains=q)
    if request.headers.get('HX-Request'):
        return _tabla(request, qs)
    return render(request, 'clientes/lista.html', {'clientes': qs, 'q': q})


@grupo_requerido('clientes')
def crear(request):
    return _form(request, None)


@grupo_requerido('clientes')
def editar(request, pk):
    return _form(request, get_object_or_404(Cliente, pk=pk))


@grupo_requerido('clientes')
@require_POST
def eliminar(request, pk):
    cliente = get_object_or_404(Cliente, pk=pk)
    try:
        cliente.delete()
    except ProtectedError:
        messages.error(request, 'No se puede eliminar: el cliente tiene facturas asociadas.')
    else:
        messages.success(request, f'Cliente "{cliente.nombre}" eliminado.')
    return redirect('clientes:lista')


def _form(request, instancia):
    from clientes.forms import ClienteForm
    form = ClienteForm(instance=instancia)
    if request.method == 'POST':
        form = ClienteForm(request.POST, instance=instancia)
        if form.is_valid():
            obj = form.save()
            messages.success(request, f'Cliente "{obj.nombre}" guardado.')
            return redirect('clientes:lista')
    return render(request, 'clientes/form.html',
                  {'form': form, 'objeto': instancia})
