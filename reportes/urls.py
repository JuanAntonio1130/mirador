from django.urls import path

from reportes import views

app_name = 'reportes'

urlpatterns = [
    path('', views.menu, name='menu'),
    path('ventas/pdf/', views.ventas_pdf, name='ventas_pdf'),
    path('ventas/csv/', views.ventas_csv, name='ventas_csv'),
    path('consumo/pdf/', views.consumo_pdf, name='consumo_pdf'),
    path('consumo/csv/', views.consumo_csv, name='consumo_csv'),
    path('rentabilidad/pdf/', views.rentabilidad_pdf, name='rentabilidad_pdf'),
    path('nomina/pdf/', views.nomina_pdf, name='nomina_pdf'),
]
