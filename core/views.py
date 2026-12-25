"""Vistas del núcleo: acceso, inicio, empresa, usuarios y respaldo."""
import shutil
import tempfile
from pathlib import Path

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login as auth_login, update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import Group, User
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from core.forms import (CambiarPasswordForm, EmpresaForm, LoginForm, UsuarioEdicionForm,
                        UsuarioForm)
from core.models import Empresa
from core.perms import GRUPOS_MODULOS, grupo_requerido
from core.utils import crear_respaldo_zip
from facturacion.models import Factura


@login_required
def inicio(request):
    """Pantalla de bienvenida con accesos directos y resumen del mes en curso."""
    hoy = timezone.localdate()
    facturas_mes = (Factura.objects.exclude(estado='BORRADOR')
                    .filter(fecha_emision__month=hoy.month,
                            fecha_emision__year=hoy.year)
                    .prefetch_related('lineas'))
    resumen = {
        'facturas_mes': facturas_mes.count(),
        'total_mes': sum((f.total_general for f in facturas_mes), 0),
        'pendientes': Factura.objects.filter(estado='FINAL').count(),
        'proformas': Factura.objects.filter(estado='PROFORMA').count(),
    }
    return render(request, 'core/inicio.html', {'resumen': resumen})


def vista_login(request):
    if request.user.is_authenticated:
        return redirect('core:inicio')
    if request.method == 'POST':
        form = LoginForm(request, data=request.POST)
        if form.is_valid():
            auth_login(request, form.get_user())
            messages.success(request, f'Bienvenido, {form.get_user().get_full_name() or form.get_user().username}.')
            return redirect('core:inicio')
    else:
        form = LoginForm()
    return render(request, 'core/login.html', {'form': form})


@login_required
def vista_logout(request):
    from django.contrib.auth import logout as auth_logout
    auth_logout(request)
    messages.info(request, 'Sesión cerrada correctamente.')
    return redirect('core:login')


@login_required
def cambiar_password(request):
    form = CambiarPasswordForm(request.user)
    if request.method == 'POST':
        form = CambiarPasswordForm(request.user, request.POST)
        if form.is_valid():
            request.user.set_password(form.cleaned_data['nueva1'])
            request.user.save()
            update_session_auth_hash(request, request.user)
            messages.success(request, 'Contraseña actualizada correctamente.')
            return redirect('core:inicio')
    return render(request, 'core/cambiar_password.html', {'form': form})


@grupo_requerido('usuarios')
def lista_usuarios(request):
    usuarios = User.objects.order_by('username')
    return render(request, 'core/usuarios.html', {'usuarios': usuarios})


@grupo_requerido('usuarios')
def crear_usuario(request):
    form = UsuarioForm()
    if request.method == 'POST':
        form = UsuarioForm(request.POST)
        if form.is_valid():
            u = form.save()
            u.groups.set(form.cleaned_data['grupos'])
            messages.success(request, f'Usuario "{u.username}" creado.')
            return redirect('core:usuarios')
    return render(request, 'core/usuario_form.html', {'form': form, 'titulo': 'Nuevo usuario'})


@grupo_requerido('usuarios')
def editar_usuario(request, pk):
    u = User.objects.get(pk=pk)
    if request.method == 'POST':
        form = UsuarioEdicionForm(request.POST)
        if form.is_valid():
            u.first_name = form.cleaned_data['first_name']
            u.email = form.cleaned_data['email']
            u.is_active = form.cleaned_data['activo']
            if form.cleaned_data['password1']:
                u.set_password(form.cleaned_data['password1'])
            u.save()
            u.groups.set(form.cleaned_data['grupos'])
            messages.success(request, f'Usuario "{u.username}" actualizado.')
            return redirect('core:usuarios')
    else:
        form = UsuarioEdicionForm(initial={
            'first_name': u.first_name, 'email': u.email, 'activo': u.is_active,
            'grupos': u.groups.values_list('id', flat=True)})
    return render(request, 'core/usuario_form.html',
                  {'form': form, 'titulo': f'Editar usuario: {u.username}', 'objeto': u})


@grupo_requerido('usuarios')
@require_POST
def borrar_usuario(request, pk):
    u = get_object_or_404(User, pk=pk)
    if u == request.user:
        messages.error(request, 'No puede eliminar su propio usuario.')
    else:
        u.is_active = False
        u.save()
        messages.info(request, f'Usuario "{u.username}" desactivado.')
    return redirect('core:usuarios')


@grupo_requerido('usuarios')
def empresa_config(request):
    """Configuración de empresa: datos + carga de logo, sello y firma."""
    instancia = Empresa.get_solo()
    form = EmpresaForm(instance=instancia)
    if request.method == 'POST':
        form = EmpresaForm(request.POST, request.FILES, instance=instancia)
        if form.is_valid():
            if request.POST.get('logo-clear'):
                instancia.logo = None
            if request.POST.get('sello-clear'):
                instancia.sello = None
            if request.POST.get('firma-clear'):
                instancia.firma = None
            form.save()
            messages.success(request,
                             'Configuración guardada. El logo/sello/firma se aplican '
                             'de inmediato en la web y en todos los PDF.')
            return redirect('core:empresa')
    return render(request, 'core/empresa.html', {'form': form, 'objeto': instancia})


@login_required
def respaldo_db(request):
    """Descarga un ZIP con la base de datos SQLite y los archivos subidos."""
    if not (request.user.is_superuser or request.user.groups.filter(
            name__in=GRUPOS_MODULOS['usuarios']).exists()):
        messages.error(request, 'Solo el Administrador puede generar respaldos.')
        return redirect('core:inicio')
    nombre = timezone.localdate().strftime('respaldo_mirador_%Y-%m-%d.zip')
    respuesta = HttpResponse(crear_respaldo_zip().read(), content_type='application/zip')
    respuesta['Content-Disposition'] = f'attachment; filename="{nombre}"'
    return respuesta
