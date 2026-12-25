"""Facturación: clientes ya en app `clientes`; aquí Factura, líneas, pagos."""
from decimal import Decimal

from django.db import models, transaction
from django.utils import timezone

from inventario.services import (recalcular_consumo_factura,
                                 suspender_recalculo_consumo)


class Factura(models.Model):
    """Documento comercial: Borrador → Proforma → Factura Final → Pagada.
    Correlativo automático N° 001, 002..."""

    ESTADOS = [
        ('BORRADOR', 'Borrador'),
        ('PROFORMA', 'Proforma'),
        ('FINAL', 'Factura Final'),
        ('PAGADA', 'Pagada'),
    ]

    numero = models.PositiveIntegerField('N° correlativo', editable=False, db_index=True)
    cliente = models.ForeignKey('clientes.Cliente', on_delete=models.PROTECT,
                                related_name='facturas')
    concepto = models.CharField('Concepto del evento', max_length=160,
                                help_text='Ej.: PAUSA CAFÉ Y ALMUERZO')
    lugar = models.CharField('Lugar', max_length=120, default='Bata')
    estado = models.CharField('Estado', max_length=10, choices=ESTADOS,
                              default='PROFORMA')
    fecha_emision = models.DateField('Fecha de emisión', default=timezone.localdate)
    notas = models.TextField('Notas', blank=True)
    creado = models.DateTimeField(auto_now_add=True)
    actualizado = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-numero']
        verbose_name = 'Factura / Proforma'
        verbose_name_plural = 'Facturas / Proformas'

    def __str__(self):
        return f'Factura N° {self.numero:03d} — {self.cliente.nombre}'

    # ------------------------------------------------------------- cálculos --
    @property
    def total_general(self):
        return sum((l.total for l in self.lineas.all()), Decimal('0'))

    @property
    def total_pagado(self):
        return sum((p.monto for p in self.pagos.all()), Decimal('0'))

    @property
    def saldo(self):
        return self.total_general - self.total_pagado

    @property
    def num_dias(self):
        return self.lineas.values('fecha').distinct().count()

    @property
    def total_comensales(self):
        """Suma de comensales de la primera línea de cada día (50 × 6 días)."""
        total = 0
        for _fecha, lineas in self.grupos_dias:
            if lineas:
                total += lineas[0].comensales
        return total

    @property
    def comensales_por_dia(self):
        """Comensales por día (máximo de las líneas del evento)."""
        cantidades = list(self.lineas.values_list('comensales', flat=True))
        return max(cantidades) if cantidades else 0

    @property
    def costo_insumos(self):
        return sum((c.costo for c in self.consumos.all()), Decimal('0'))

    @property
    def titulo_estado(self):
        return dict(self.ESTADOS).get(self.estado, self.estado)

    @property
    def numero03(self):
        return f'{self.numero:03d}'

    @property
    def grupos_dias(self):
        """Líneas agrupadas por fecha (orden ascendente) para el PDF.
        El concepto se ordena por orden de creación del menú (id)."""
        grupos = {}
        for linea in self.lineas.all().order_by('fecha', 'menu__id', 'concepto_texto'):
            grupos.setdefault(linea.fecha, []).append(linea)
        return sorted(grupos.items())

    # ------------------------------------------------------------- correlativo
    @staticmethod
    def siguiente_numero():
        ultimo = Factura.objects.order_by('-numero').first()
        return (ultimo.numero + 1) if ultimo else 1

    def save(self, *args, **kwargs):
        if not self.numero:
            with transaction.atomic():
                self.numero = self.siguiente_numero()
                super().save(*args, **kwargs)
        else:
            super().save(*args, **kwargs)

    def convertir_a_final(self):
        if self.estado in ('BORRADOR', 'PROFORMA'):
            self.estado = 'FINAL'
            self.save(update_fields=['estado', 'actualizado'])
        return self

    def marcar_pagada_si_saldo_cero(self):
        if self.estado == 'FINAL' and self.saldo <= 0:
            self.estado = 'PAGADA'
            self.save(update_fields=['estado', 'actualizado'])

    def duplicar(self):
        """Copia el evento como nueva Proforma en borrador con líneas idénticas."""
        with transaction.atomic(), suspender_recalculo_consumo():
            copia = Factura.objects.create(
                cliente=self.cliente, concepto=self.concepto, lugar=self.lugar,
                estado='BORRADOR', fecha_emision=timezone.localdate(),
                notas=self.notas)
            for linea in self.lineas.all():
                LineaFactura.objects.create(
                    factura=copia, fecha=linea.fecha, comensales=linea.comensales,
                    menu=linea.menu, concepto_texto=linea.concepto_texto,
                    precio=linea.precio)
            recalcular_consumo_factura(copia)
        return copia

    def refrescar_consumo(self):
        recalcular_consumo_factura(self)


class LineaFactura(models.Model):
    """Una fila del cuerpo de la factura: un día, un concepto y su precio."""
    factura = models.ForeignKey(Factura, on_delete=models.CASCADE, related_name='lineas')
    fecha = models.DateField('Día del servicio')
    comensales = models.PositiveIntegerField('Comensales', default=0)
    menu = models.ForeignKey('inventario.Menu', on_delete=models.SET_NULL,
                             related_name='lineas', blank=True, null=True,
                             verbose_name='Concepto (menú)')
    concepto_texto = models.CharField('Concepto libre', max_length=120, blank=True,
                                      help_text='Usar solo si el concepto no es un menú '
                                                'con receta (no calcula consumo)')
    precio = models.DecimalField('Precio por comensal (FCFA)', max_digits=12,
                                 decimal_places=2, default=0)
    total = models.DecimalField('Total (FCFA)', max_digits=14, decimal_places=2,
                                editable=False, default=0)

    class Meta:
        ordering = ['fecha', 'menu', 'concepto_texto']
        verbose_name = 'Línea de factura'
        verbose_name_plural = 'Líneas de factura'

    def __str__(self):
        concepto = self.menu or self.concepto_texto or '—'
        return f'{self.fecha}: {concepto} × {self.comensales}'

    def save(self, *args, **kwargs):
        self.total = Decimal(self.comensales) * Decimal(self.precio)
        super().save(*args, **kwargs)


class Pago(models.Model):
    METODOS = [
        ('EFECTIVO', 'Efectivo'),
        ('TRANSFERENCIA', 'Transferencia'),
        ('CHEQUE', 'Cheque'),
        ('MOVIL', 'Pago móvil'),
        ('OTRO', 'Otro'),
    ]
    factura = models.ForeignKey(Factura, on_delete=models.CASCADE, related_name='pagos')
    fecha = models.DateField('Fecha del pago', default=timezone.localdate)
    monto = models.DecimalField('Monto (FCFA)', max_digits=14, decimal_places=2)
    metodo = models.CharField('Método', max_length=20, choices=METODOS,
                              default='EFECTIVO')
    referencia = models.CharField('Referencia', max_length=80, blank=True)
    notas = models.CharField('Notas', max_length=160, blank=True)
    creado = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-fecha']
        verbose_name = 'Pago recibido'
        verbose_name_plural = 'Pagos recibidos'

    def __str__(self):
        return f'Pago {self.monto} — Factura N° {self.factura.numero:03d}'
