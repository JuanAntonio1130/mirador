from django.urls import path

from personal import pdf, views

app_name = 'personal'

urlpatterns = [
    path('empleados/', views.empleados, name='empleados'),
    path('empleados/nuevo/', views.empleado_crear, name='empleado_crear'),
    path('empleados/<int:pk>/', views.empleado_editar, name='empleado_editar'),
    path('empleados/<int:pk>/eliminar/', views.empleado_eliminar,
         name='empleado_eliminar'),
    path('empleados/csv/', views.empleados_csv, name='empleados_csv'),
    path('nominas-mensuales/', views.nominas_mensuales, name='nominas_mensuales'),
    path('nominas-mensuales/nueva/', views.nomina_mensual_crear, name='nomina_mensual_crear'),
    path('nominas-mensuales/<int:pk>/', views.nomina_mensual_detalle,
         name='nomina_mensual_detalle'),
    path('nominas-mensuales/<int:pk>/rellenar-salarios/',
         views.nomina_mensual_rellenar_salarios,
         name='nomina_mensual_rellenar_salarios'),
    path('nominas-mensuales/<int:pk>/estado/', views.nomina_mensual_cambiar_estado,
         name='nomina_mensual_estado'),
    path('nominas-mensuales/<int:pk>/editar/', views.nomina_mensual_editar,
         name='nomina_mensual_editar'),
    path('nominas-mensuales/<int:pk>/pdf/', pdf.nomina_mensual_pdf, name='nomina_mensual_pdf'),
    path('nominas-evento/', views.nominas_evento, name='nominas_evento'),
    path('nominas-evento/nueva/', views.nomina_evento_crear, name='nomina_evento_crear'),
    path('nominas-evento/<int:pk>/', views.nomina_evento_detalle,
         name='nomina_evento_detalle'),
    path('nominas-evento/<int:pk>/editar/', views.nomina_evento_editar,
         name='nomina_evento_editar'),
    path('nominas-evento/<int:pk>/pdf/', pdf.nomina_evento_pdf, name='nomina_evento_pdf'),
]
