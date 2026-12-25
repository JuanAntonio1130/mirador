from django.contrib import admin

from inventario.services import (recalcular_consumo_factura,
                                 suspender_recalculo_consumo)

from facturacion.models import Factura, LineaFactura, Pago


class LineaInline(admin.TabularInline):
    model = LineaFactura
    extra = 3


class PagoInline(admin.TabularInline):
    model = Pago
    extra = 0


@admin.register(Factura)
class FacturaAdmin(admin.ModelAdmin):
    list_display = ('numero', 'cliente', 'concepto', 'lugar', 'estado',
                    'fecha_emision', 'total_general')
    list_filter = ('estado', 'fecha_emision')
    search_fields = ('cliente__nombre', 'concepto')
    inlines = [LineaInline, PagoInline]

    def save_formset(self, request, form, formset, change):
        with suspender_recalculo_consumo():
            super().save_formset(request, form, formset, change)
        if isinstance(formset.instance, Factura):
            recalcular_consumo_factura(formset.instance)

    def delete_model(self, request, obj):
        with suspender_recalculo_consumo():
            super().delete_model(request, obj)

    def delete_queryset(self, request, queryset):
        with suspender_recalculo_consumo():
            super().delete_queryset(request, queryset)


@admin.register(Pago)
class PagoAdmin(admin.ModelAdmin):
    list_display = ('factura', 'fecha', 'monto', 'metodo')
