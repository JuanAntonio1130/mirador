from django.contrib import admin

from personal.models import (Empleado, LineaNominaEvento, LineaNominaMensual,
                             NominaEvento, NominaMensual)


@admin.register(Empleado)
class EmpleadoAdmin(admin.ModelAdmin):
    list_display = ('nombre', 'cedula', 'cargo_mostrar', 'salario_base', 'tarifa_dia',
                    'activo')
    list_filter = ('cargo', 'activo')


class LineaMensualInline(admin.TabularInline):
    model = LineaNominaMensual
    extra = 3


@admin.register(NominaMensual)
class NominaMensualAdmin(admin.ModelAdmin):
    list_display = ('__str__', 'estado', 'total_neto')
    inlines = [LineaMensualInline]

    def has_change_permission(self, request, obj=None):
        if obj and obj.estado == 'CERRADA':
            return False
        return super().has_change_permission(request, obj)


class LineaEventoInline(admin.TabularInline):
    model = LineaNominaEvento
    extra = 3


@admin.register(NominaEvento)
class NominaEventoAdmin(admin.ModelAdmin):
    list_display = ('__str__', 'total_pagar')
    inlines = [LineaEventoInline]
