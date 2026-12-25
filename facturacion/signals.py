"""Señales: el consumo se recalcula automáticamente al modificar líneas o pagos."""
from django.db.models.signals import post_delete, post_save
from django.dispatch import receiver

from facturacion.models import Factura, LineaFactura, Pago
from inventario.services import recalculo_consumo_activo


@receiver(post_save, sender=LineaFactura)
@receiver(post_delete, sender=LineaFactura)
def recalcular_al_cambiar_lineas(sender, instance, **kwargs):
    if not instance.factura_id or not recalculo_consumo_activo():
        return
    try:
        factura = Factura.objects.get(pk=instance.factura_id)
    except Factura.DoesNotExist:
        return
    factura.refrescar_consumo()


@receiver(post_save, sender=Pago)
def verificar_pagada(sender, instance, **kwargs):
    instance.factura.marcar_pagada_si_saldo_cero()
