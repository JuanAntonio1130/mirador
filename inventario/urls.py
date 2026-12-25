from django.urls import path

from inventario import views

app_name = 'inventario'

urlpatterns = [
    path('insumos/', views.insumos, name='insumos'),
    path('insumos/nuevo/', views.insumo_crear, name='insumo_crear'),
    path('insumos/<int:pk>/', views.insumo_editar, name='insumo_editar'),
    path('insumos/<int:pk>/eliminar/', views.insumo_eliminar,
         name='insumo_eliminar'),
    path('insumos/csv/', views.insumos_csv, name='insumos_csv'),
    path('menus/', views.menus, name='menus'),
    path('menus/nuevo/', views.menu_crear, name='menu_crear'),
    path('menus/<int:pk>/', views.menu_editar, name='menu_editar'),
    path('menus/<int:pk>/eliminar/', views.menu_eliminar, name='menu_eliminar'),
    path('consumos/<int:factura_id>/', views.consumo_evento, name='consumo_evento'),
    path('consumos/csv/', views.consumos_csv, name='consumos_csv'),
]
