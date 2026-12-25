"""Helper de permisos por grupo de la plataforma."""
from functools import wraps

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied

GRUPOS_MODULOS = {
    # módulo -> grupos autorizados (el superusuario siempre pasa)
    'clientes': ['Administrador', 'Cajero/Facturación'],
    'facturacion': ['Administrador', 'Cajero/Facturación'],
    'inventario': ['Administrador', 'Cocina/Inventario'],
    'analisis': ['Administrador', 'Cajero/Facturación', 'Cocina/Inventario'],
    'personal': ['Administrador', 'RRHH/Nómina'],
    'reportes': ['Administrador', 'Cajero/Facturación', 'Cocina/Inventario', 'RRHH/Nómina'],
    'usuarios': ['Administrador'],
}


def grupo_requerido(*modulos):
    """Decorator: exige sesión y pertenencia a los grupos de los módulos indicados.
    El superusuario (usuario root) siempre tiene acceso."""
    grupos = set()
    for m in modulos:
        grupos.update(GRUPOS_MODULOS.get(m, []))

    def decorator(view):
        @wraps(view)
        def _wrapped(request, *args, **kwargs):
            u = request.user
            if u.is_superuser or u.groups.filter(name__in=grupos).exists():
                return view(request, *args, **kwargs)
            raise PermissionDenied('No tiene permisos para acceder a este módulo.')
        return login_required(_wrapped)
    return decorator
