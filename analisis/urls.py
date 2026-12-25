from django.urls import path

from analisis import pdf, views

app_name = 'analisis'

urlpatterns = [
    path('', views.dashboard, name='dashboard'),
    path('estimador/', views.estimador, name='estimador'),
    path('lista-compras/pdf/', pdf.lista_compras_pdf, name='lista_compras_pdf'),
    path('lista-compras/csv/', pdf.lista_compras_csv, name='lista_compras_csv'),
]
