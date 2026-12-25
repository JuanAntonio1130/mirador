from django.contrib import admin

from inventario.models import Insumo, Menu, RecetaDetalle, ConsumoEvento


class RecetaInline(admin.TabularInline):
    model = RecetaDetalle
    extra = 2


@admin.register(Insumo)
class InsumoAdmin(admin.ModelAdmin):
    list_display = ('nombre', 'categoria', 'unidad', 'costo_unitario')
    list_filter = ('categoria',)
    search_fields = ('nombre',)


@admin.register(Menu)
class MenuAdmin(admin.ModelAdmin):
    list_display = ('nombre', 'tipo', 'precio_comensal', 'costo_receta')
    list_filter = ('tipo',)
    inlines = [RecetaInline]


@admin.register(ConsumoEvento)
class ConsumoEventoAdmin(admin.ModelAdmin):
    list_display = ('factura', 'insumo', 'cantidad', 'costo')
