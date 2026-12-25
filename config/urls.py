"""URLs principales de la plataforma."""
from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path
from django.views.static import serve as static_serve

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', include('core.urls')),
    path('clientes/', include('clientes.urls')),
    path('facturacion/', include('facturacion.urls')),
    path('inventario/', include('inventario.urls')),
    path('analisis/', include('analisis.urls')),
    path('personal/', include('personal.urls')),
    path('reportes/', include('reportes.urls')),
]

# Media (logo/sello/firma) servida por Django: despliegue simple en red local.
# En producción con VPS se recomienda Nginx para /media/ (ver README).
urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
urlpatterns += [
    path('media/<path:path>', static_serve, {'document_root': settings.MEDIA_ROOT}),
]
