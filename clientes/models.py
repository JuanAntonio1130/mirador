"""Modelos de clientes."""
from django.db import models


class Cliente(models.Model):
    nombre = models.CharField('Nombre / Razón social', max_length=120, unique=True)
    nif = models.CharField('NIF / Cédula', max_length=40, blank=True)
    telefono = models.CharField('Teléfono', max_length=40, blank=True)
    email = models.EmailField('Correo', blank=True)
    direccion = models.CharField('Dirección', max_length=200, blank=True)
    notas = models.TextField('Notas', blank=True)
    activo = models.BooleanField(default=True)
    creado = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['nombre']
        verbose_name = 'Cliente'
        verbose_name_plural = 'Clientes'

    def __str__(self):
        return self.nombre
