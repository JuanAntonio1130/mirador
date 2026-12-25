"""Administración de Django: modelo Empresa y utilidades."""
from django.contrib import admin

from core.models import Empresa


@admin.register(Empresa)
class EmpresaAdmin(admin.ModelAdmin):
    list_display = ('nombre_comercial', 'telefono', 'ubicacion')
