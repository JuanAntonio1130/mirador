"""Insumos, menús/conceptos, recetas y consumo calculado por evento."""
from decimal import Decimal

from django.db import models


class Insumo(models.Model):
    CATEGORIAS = [
        ('PROTEINA', 'Proteína'),
        ('CARBOHIDRATO', 'Carbohidrato / Cereal'),
        ('VERDURA', 'Verdura / Ensalada'),
        ('BEBIDA', 'Bebida'),
        ('PANADERIA', 'Panadería'),
        ('OTROS', 'Otros'),
    ]
    UNIDADES = [('kg', 'kg'), ('g', 'g'), ('l', 'litro'), ('unidad', 'unidad')]

    nombre = models.CharField('Nombre del insumo', max_length=120, unique=True)
    categoria = models.CharField('Categoría', max_length=20, choices=CATEGORIAS,
                                 default='OTROS')
    unidad = models.CharField('Unidad de medida', max_length=10, choices=UNIDADES,
                              default='kg')
    costo_unitario = models.DecimalField('Costo unitario (FCFA)', max_digits=12,
                                         decimal_places=2, default=0)
    activo = models.BooleanField(default=True)
    creado = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['nombre']
        verbose_name = 'Insumo'
        verbose_name_plural = 'Insumos'

    def __str__(self):
        return f'{self.nombre} ({self.unidad})'


class Menu(models.Model):
    """Concepto facturable (ej. Pausa Café, Almuerzo Estándar) con precio por comensal."""
    TIPOS = [
        ('PAUSA_CAFE', 'Pausa Café'),
        ('DESAYUNO', 'Desayuno'),
        ('ALMUERZO', 'Almuerzo'),
        ('CENA', 'Cena'),
        ('BUFFET', 'Buffet / Evento'),
        ('OTRO', 'Otro'),
    ]

    nombre = models.CharField('Nombre del concepto', max_length=120, unique=True)
    tipo = models.CharField('Tipo', max_length=20, choices=TIPOS, default='OTRO')
    precio_comensal = models.DecimalField('Precio por comensal (FCFA)', max_digits=12,
                                          decimal_places=2, default=0)
    descripcion = models.TextField('Descripción', blank=True)
    activo = models.BooleanField(default=True)
    creado = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['nombre']
        verbose_name = 'Menú / Concepto'
        verbose_name_plural = 'Menús / Conceptos'

    def __str__(self):
        return self.nombre

    @property
    def costo_receta(self):
        """Costo de insumos por comensal según la receta actual."""
        total = sum(
            (r.cantidad * r.insumo.costo_unitario for r in self.recetas.all()),
            Decimal('0'),
        )
        return total.quantize(Decimal('0.01'))


class RecetaDetalle(models.Model):
    """Cantidad de un insumo por comensal dentro de un menú."""
    menu = models.ForeignKey(Menu, on_delete=models.CASCADE, related_name='recetas')
    insumo = models.ForeignKey(Insumo, on_delete=models.CASCADE, related_name='recetas')
    cantidad = models.DecimalField('Cantidad por comensal', max_digits=10, decimal_places=4)

    class Meta:
        unique_together = ('menu', 'insumo')
        ordering = ['insumo__nombre']
        verbose_name = 'Receta (ingrediente por comensal)'
        verbose_name_plural = 'Recetas (ingredientes por comensal)'

    def __str__(self):
        return f'{self.menu}: {self.cantidad} {self.insumo.unidad} de {self.insumo.nombre}'


class ConsumoEvento(models.Model):
    """Consumo total calculado de un insumo para una factura/evento.
    Se recalcula automáticamente al guardar la factura o sus líneas."""
    factura = models.ForeignKey('facturacion.Factura', on_delete=models.CASCADE,
                                related_name='consumos')
    insumo = models.ForeignKey(Insumo, on_delete=models.PROTECT, related_name='consumos')
    cantidad = models.DecimalField('Cantidad total', max_digits=12, decimal_places=3,
                                   default=0)
    costo = models.DecimalField('Costo estimado (FCFA)', max_digits=14, decimal_places=2,
                                default=0)
    recalculado = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ('factura', 'insumo')
        verbose_name = 'Consumo de evento'
        verbose_name_plural = 'Consumos de eventos'

    def __str__(self):
        return f'{self.factura}: {self.insumo} = {self.cantidad}'
