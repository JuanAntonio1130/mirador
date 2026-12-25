from django.apps import AppConfig


class FacturacionConfig(AppConfig):
    name = 'facturacion'

    def ready(self):
        from facturacion import signals  # noqa: F401  registra las señales
