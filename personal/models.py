"""Empleados y nóminas: mensual fija del restaurante y pagos por catering."""
from decimal import Decimal

from django.db import models


class Empleado(models.Model):
    CARGOS = [
        ('CHEF', 'Chef'),
        ('COCINERO', 'Cocinero'),
        ('AYUDANTE', 'Ayudante de cocina'),
        ('CAMARERO', 'Camarero'),
        ('MONTADOR', 'Montador'),
        ('CAJERO', 'Cajero'),
        ('LIMPIEZA', 'Limpieza'),
        ('OTRO', 'Otro'),
    ]

    nombre = models.CharField('Nombre completo', max_length=120)
    cedula = models.CharField('Cédula / ID', max_length=40, blank=True)
    cargo = models.CharField('Cargo', max_length=20, choices=CARGOS, default='COCINERO')
    cargo_detalle = models.CharField('Cargo (detalle si "Otro")', max_length=60, blank=True)
    salario_base = models.DecimalField('Salario base mensual (FCFA)', max_digits=12,
                                       decimal_places=2, default=0)
    tarifa_dia = models.DecimalField('Tarifa por día de catering (FCFA)', max_digits=12,
                                     decimal_places=2, default=0)
    telefono = models.CharField('Teléfono', max_length=40, blank=True)
    activo = models.BooleanField(default=True)
    creado = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['nombre']
        verbose_name = 'Empleado'
        verbose_name_plural = 'Empleados'

    def __str__(self):
        return self.nombre

    @property
    def cargo_mostrar(self):
        if self.cargo == 'OTRO' and self.cargo_detalle:
            return self.cargo_detalle
        return self.get_cargo_display()


class NominaMensual(models.Model):
    """Nómina fija del restaurante para un mes concreto."""
    ESTADOS = [('BORRADOR', 'Borrador'), ('CERRADA', 'Cerrada')]
    mes = models.PositiveSmallIntegerField('Mes')
    anio = models.PositiveSmallIntegerField('Año')
    estado = models.CharField('Estado', max_length=10, choices=ESTADOS, default='BORRADOR')
    notas = models.TextField('Notas', blank=True)
    creado = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('mes', 'anio')
        ordering = ['-anio', '-mes']
        verbose_name = 'Nómina mensual (restaurante)'
        verbose_name_plural = 'Nóminas mensuales (restaurante)'

    def __str__(self):
        return f'Nómina {self.get_mes_nombre()} {self.anio}'

    MESES = ['Enero', 'Febrero', 'Marzo', 'Abril', 'Mayo', 'Junio', 'Julio',
             'Agosto', 'Septiembre', 'Octubre', 'Noviembre', 'Diciembre']

    def get_mes_nombre(self):
        return self.MESES[self.mes - 1]

    @property
    def total_neto(self):
        return sum((l.neto for l in self.lineas.all()), Decimal('0'))


class LineaNominaMensual(models.Model):
    nomina = models.ForeignKey(NominaMensual, on_delete=models.CASCADE,
                               related_name='lineas')
    empleado = models.ForeignKey(Empleado, on_delete=models.PROTECT, related_name='+')
    salario_base = models.DecimalField('Salario base (FCFA)', max_digits=12,
                                       decimal_places=2, default=0)
    bonos = models.DecimalField('Bonos (FCFA)', max_digits=12, decimal_places=2, default=0)
    deducciones = models.DecimalField('Deducciones (FCFA)', max_digits=12,
                                      decimal_places=2, default=0)

    class Meta:
        ordering = ['empleado__nombre']
        verbose_name = 'Línea de nómina mensual'
        verbose_name_plural = 'Líneas de nómina mensual'

    @property
    def neto(self):
        return self.salario_base + self.bonos - self.deducciones

    def __str__(self):
        return f'{self.nomina}: {self.empleado}'


class NominaEvento(models.Model):
    """Planilla de pago a empleados por un servicio de catering concreto."""
    factura = models.ForeignKey('facturacion.Factura', on_delete=models.PROTECT,
                                related_name='nominas_evento', verbose_name='Evento (factura)')
    fecha = models.DateField('Fecha de pago', null=True, blank=True)
    notas = models.TextField('Notas', blank=True)
    creado = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-creado']
        verbose_name = 'Nómina por evento (catering)'
        verbose_name_plural = 'Nóminas por evento (catering)'

    def __str__(self):
        return f'Planilla — Factura N° {self.factura.numero:03d} ({self.factura.cliente.nombre})'

    @property
    def total_pagar(self):
        return sum((l.subtotal for l in self.lineas.all()), Decimal('0'))


class LineaNominaEvento(models.Model):
    nomina = models.ForeignKey(NominaEvento, on_delete=models.CASCADE,
                               related_name='lineas')
    empleado = models.ForeignKey(Empleado, on_delete=models.PROTECT, related_name='+')
    rol = models.CharField('Rol en el evento', max_length=60)
    dias = models.DecimalField('Días trabajados', max_digits=5, decimal_places=1, default=1)
    tarifa_dia = models.DecimalField('Tarifa por día (FCFA)', max_digits=12,
                                     decimal_places=2, default=0)

    class Meta:
        ordering = ['empleado__nombre']
        verbose_name = 'Línea de nómina por evento'
        verbose_name_plural = 'Líneas de nómina por evento'

    @property
    def subtotal(self):
        return self.dias * self.tarifa_dia

    def __str__(self):
        return f'{self.nomina}: {self.empleado} ({self.rol})'
