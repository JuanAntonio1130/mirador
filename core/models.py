"""Modelos del núcleo: configuración de la empresa (singleton)."""
from django.core.validators import FileExtensionValidator
from django.db import models


class Empresa(models.Model):
    """Configuración única de la empresa. El logo/sello/firma se muestran
    automáticamente en la web y en todos los PDF generados."""

    nombre_comercial = models.CharField('Nombre comercial', max_length=120,
                                        default='Restaurante El Mirador de Kilimanjaro')
    telefono = models.CharField('Teléfono', max_length=40, default='00240 222 23 17 10')
    ubicacion = models.CharField('Ubicación', max_length=120, default='Bata - Litoral')
    direccion = models.CharField('Dirección', max_length=200, blank=True,
                                 default='Av. de la Independencia, Bata')
    moneda = models.CharField('Moneda', max_length=20, default='FCFA')
    pais = models.CharField('País', max_length=60, default='Guinea Ecuatorial')
    # Margen aplicado sobre el costo de insumos para el precio sugerido (0.35 = +35 %)
    margen_sugerido = models.DecimalField('Margen sugerido (p. ej. 0.35)', max_digits=5,
                                          decimal_places=2, default=0.35)
    logo = models.ImageField('Logotipo (PNG/JPG)', upload_to='empresa/',
                             blank=True, null=True,
                             validators=[FileExtensionValidator(['png', 'jpg', 'jpeg'])])
    sello = models.ImageField('Sello / stamp (PNG)', upload_to='empresa/',
                              blank=True, null=True,
                              validators=[FileExtensionValidator(['png', 'jpg', 'jpeg'])])
    firma = models.ImageField('Firma autorizada (PNG)', upload_to='empresa/',
                              blank=True, null=True,
                              validators=[FileExtensionValidator(['png', 'jpg', 'jpeg'])])
    actualizado = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Configuración de empresa'
        verbose_name_plural = 'Configuración de empresa'

    def __str__(self):
        return self.nombre_comercial

    @classmethod
    def get_solo(cls):
        """Devuelve la única instancia creándola con valores por defecto."""
        obj = cls.objects.first()
        if obj is None:
            obj = cls.objects.create()
        return obj
