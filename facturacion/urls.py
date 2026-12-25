from django.urls import path

from facturacion import pdf, views

app_name = 'facturacion'

urlpatterns = [
    path('', views.lista, name='lista'),
    path('nuevo/', views.crear, name='crear'),
    path('<int:pk>/', views.detalle, name='detalle'),
    path('<int:pk>/editar/', views.editar, name='editar'),
    path('<int:pk>/pdf/', pdf.factura_pdf, name='pdf'),
    path('<int:pk>/convertir/', views.convertir_final, name='convertir'),
    path('<int:pk>/pago/', views.registrar_pago, name='pago'),
    path('<int:pk>/duplicar/', views.duplicar, name='duplicar'),
    path('<int:pk>/borrar/', views.borrar, name='borrar'),
    path('csv/', views.exportar_csv, name='csv'),
    path('desde-estimacion/', views.crear_desde_estimacion, name='desde_estimacion'),
]
