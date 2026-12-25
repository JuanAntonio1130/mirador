"""URLs del núcleo."""
from django.urls import path

from core import views

app_name = 'core'

urlpatterns = [
    path('', views.inicio, name='inicio'),
    path('login/', views.vista_login, name='login'),
    path('logout/', views.vista_logout, name='logout'),
    path('cambiar-password/', views.cambiar_password, name='cambiar_password'),
    path('empresa/', views.empresa_config, name='empresa'),
    path('usuarios/', views.lista_usuarios, name='usuarios'),
    path('usuarios/nuevo/', views.crear_usuario, name='usuario_nuevo'),
    path('usuarios/<int:pk>/', views.editar_usuario, name='usuario_editar'),
    path('usuarios/<int:pk>/borrar/', views.borrar_usuario, name='usuario_borrar'),
    path('respaldo/', views.respaldo_db, name='respaldo'),
]
