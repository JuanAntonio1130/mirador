"""Context processor: empresa disponible en todas las plantillas."""
from core.models import Empresa


def empresa_global(request):
    u = request.user
    grupos = [g.name for g in u.groups.all()] if u.is_authenticated else []
    return {
        'empresa': Empresa.get_solo(),
        'grupos': grupos,
        'es_admin': u.is_authenticated and (u.is_superuser or 'Administrador' in grupos),
    }
