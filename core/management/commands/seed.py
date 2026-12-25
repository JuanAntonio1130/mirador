"""
Comando de inicialización: python manage.py seed [--solo-estructura | --demo]

- Crea los 4 grupos de permisos.
- Crea el usuario root "Juan Antonio" con contraseña aleatoria inicial.
- Copia el logotipo incluido a la configuración de la empresa.
- Con --demo: insumos, menús con recetas, clientes, facturas de ejemplo
  (incluida la proforma FRS de 6 días del ejemplo real), empleados y nóminas.
"""
import shutil
from datetime import timedelta
from decimal import Decimal
from pathlib import Path

from django.contrib.auth.models import Group, User
from django.core.management.base import BaseCommand
from django.utils import timezone
from django.utils.crypto import get_random_string

from core.models import Empresa
from facturacion.models import Factura, LineaFactura
from inventario.models import Insumo, Menu, RecetaDetalle
from inventario.services import (recalcular_consumo_factura,
                                 suspender_recalculo_consumo)
from personal.models import (Empleado, LineaNominaEvento, LineaNominaMensual,
                             NominaEvento, NominaMensual)

GRUPOS = ['Administrador', 'Cajero/Facturación', 'Cocina/Inventario', 'RRHH/Nómina']

BASE_DIR = Path(__file__).resolve().parent.parent.parent.parent


class Command(BaseCommand):
    help = 'Inicializa grupos, usuario root, empresa y (opcional) datos de ejemplo.'

    def add_arguments(self, parser):
        parser.add_argument('--demo', action='store_true',
                            help='Crea también datos de ejemplo ficticios.')
        parser.add_argument('--solo-estructura', action='store_true',
                            help='Solo grupos + usuario root + empresa.')

    def handle(self, *args, **options):
        self.grupos()
        self.usuario_root()
        self.empresa()
        if options['demo'] and not options['solo_estructura']:
            self.demo()
        self.stdout.write(self.style.SUCCESS('✔ Inicialización completada.'))

    # ------------------------------------------------------------------
    def grupos(self):
        for nombre in GRUPOS:
            Group.objects.get_or_create(name=nombre)
        self.stdout.write('✔ Grupos de roles creados.')

    def usuario_root(self):
        if not User.objects.filter(username='Juan Antonio').exists():
            password = get_random_string(40)
            User.objects.create_superuser(
                username='Juan Antonio',
                password=password,
                first_name='Juan Antonio',
                email='',
            )
            self.stdout.write(self.style.WARNING(
                '✔ Usuario root creado. Contraseña inicial (se muestra solo ahora): '
                f'{password}'
            ))
            self.stdout.write(
                'Guárdela de forma segura e inicie sesión para cambiarla.'
            )
        else:
            self.stdout.write(
                'ℹ El usuario root ya existía; no se modifica ni se muestra su contraseña.'
            )

    def empresa(self):
        empresa = Empresa.get_solo()
        if not empresa.logo:
            origen = BASE_DIR / 'static' / 'img' / 'logo_default.png'
            destino_dir = Empresa.logo.field.storage.path('empresa')
            Path(destino_dir).mkdir(parents=True, exist_ok=True)
            destino = Path(destino_dir) / 'logo.png'
            shutil.copyfile(origen, destino)
            empresa.logo.name = 'empresa/logo.png'
            empresa.save()
            self.stdout.write('✔ Logotipo corporativo cargado (mostrado en web y PDFs).')

    # ------------------------------------------------------------------
    def demo(self):
        if Factura.objects.exists():
            self.stdout.write('ℹ Ya hay facturas; se omiten los datos de ejemplo.')
            return
        self.stdout.write('… Creando datos de ejemplo (ficticios) …')

        insumos = {}
        datos_insumos = [
            ('Carne de cerdo', 'PROTEINA', 'kg', 3500),
            ('Carne de pollo', 'PROTEINA', 'kg', 3000),
            ('Carne de res', 'PROTEINA', 'kg', 4500),
            ('Arroz', 'CARBOHIDRATO', 'kg', 800),
            ('Ensalada (lechuga/tomate)', 'VERDURA', 'kg', 1200),
            ('Café', 'BEBIDA', 'kg', 5000),
            ('Pan', 'PANADERIA', 'unidad', 100),
            ('Azúcar', 'OTROS', 'kg', 900),
            ('Aceite', 'OTROS', 'l', 2000),
            ('Cebolla', 'VERDURA', 'kg', 600),
        ]
        for nombre, cat, unidad, costo in datos_insumos:
            insumos[nombre] = Insumo.objects.create(
                nombre=nombre, categoria=cat, unidad=unidad,
                costo_unitario=Decimal(costo))

        pausa = Menu.objects.create(nombre='Pausa Café', tipo='PAUSA_CAFE',
                                    precio_comensal=Decimal(3000),
                                    descripcion='Café + pan + azúcar por comensal')
        almuerzo = Menu.objects.create(nombre='Almuerzo Estándar', tipo='ALMUERZO',
                                       precio_comensal=Decimal(7000),
                                       descripcion='Cerdo + arroz + ensalada por comensal')
        RecetaDetalle.objects.create(menu=pausa, insumo=insumos['Café'],
                                     cantidad=Decimal('0.020'))
        RecetaDetalle.objects.create(menu=pausa, insumo=insumos['Pan'],
                                     cantidad=Decimal('2'))
        RecetaDetalle.objects.create(menu=pausa, insumo=insumos['Azúcar'],
                                     cantidad=Decimal('0.010'))
        RecetaDetalle.objects.create(menu=almuerzo, insumo=insumos['Carne de cerdo'],
                                     cantidad=Decimal('0.150'))
        RecetaDetalle.objects.create(menu=almuerzo, insumo=insumos['Arroz'],
                                     cantidad=Decimal('0.100'))
        RecetaDetalle.objects.create(menu=almuerzo, insumo=insumos['Ensalada (lechuga/tomate)'],
                                     cantidad=Decimal('0.050'))
        almuerzo_res = Menu.objects.create(nombre='Almuerzo con Res', tipo='ALMUERZO',
                                           precio_comensal=Decimal(8000),
                                           descripcion='Res + arroz + ensalada por comensal')
        RecetaDetalle.objects.create(menu=almuerzo_res, insumo=insumos['Carne de res'],
                                     cantidad=Decimal('0.150'))
        RecetaDetalle.objects.create(menu=almuerzo_res, insumo=insumos['Arroz'],
                                     cantidad=Decimal('0.100'))
        RecetaDetalle.objects.create(menu=almuerzo_res, insumo=insumos['Ensalada (lechuga/tomate)'],
                                     cantidad=Decimal('0.050'))
        almuerzo_pollo = Menu.objects.create(nombre='Almuerzo de Pollo', tipo='ALMUERZO',
                                             precio_comensal=Decimal(6500),
                                             descripcion='Pollo + arroz + ensalada por comensal')
        RecetaDetalle.objects.create(menu=almuerzo_pollo, insumo=insumos['Carne de pollo'],
                                     cantidad=Decimal('0.170'))
        RecetaDetalle.objects.create(menu=almuerzo_pollo, insumo=insumos['Arroz'],
                                     cantidad=Decimal('0.100'))

        from clientes.models import Cliente
        frs = Cliente.objects.create(nombre='FRS', telefono='+240 222 00 00 00',
                                     direccion='Base logística, Bata')
        otros = ['Ayuntamiento de Bata', 'Instituto Niefang', 'Empresa X-Catering']
        clientes_extra = [Cliente.objects.create(nombre=n) for n in otros]

        # Fechas relativas a hoy para que el dashboard muestre datos al abrir
        hoy = timezone.localdate()

        # --- Factura de ejemplo N° 52: FRS, 50 comensales × 6 días ------------
        f52_fecha = hoy - timedelta(days=25)
        f52 = Factura.objects.create(
            numero=52,
            cliente=frs, concepto='PAUSA CAFÉ Y ALMUERZO', lugar='Bata',
            estado='PROFORMA', fecha_emision=f52_fecha,
            notas='Servicio de catering de 6 días (ejemplo).')
        with suspender_recalculo_consumo():
            for i in range(6):
                dia = f52_fecha + timedelta(days=i)
                LineaFactura.objects.create(factura=f52, fecha=dia, comensales=50,
                                            menu=pausa, precio=pausa.precio_comensal)
                LineaFactura.objects.create(factura=f52, fecha=dia, comensales=50,
                                            menu=almuerzo,
                                            precio=almuerzo.precio_comensal)
        recalcular_consumo_factura(f52)

        # --- Otras facturas para el dashboard (meses anteriores) --------------
        planes = [
            (clientes_extra[0], 'ALMUERZO EVENTO INSTITUCIONAL', 120, 2,
             hoy - timedelta(days=150), 48, almuerzo),
            (clientes_extra[1], 'PAUSA CAFÉ JORNADA', 80, 1,
             hoy - timedelta(days=115), 49, pausa),
            (clientes_extra[2], 'BUFFET ANIVERSARIO', 200, 1,
             hoy - timedelta(days=80), 50, almuerzo_res),
            (clientes_extra[1], 'PAUSA CAFÉ Y ALMUERZO', 60, 2,
             hoy - timedelta(days=8), 53, almuerzo_pollo),
        ]
        for cliente, concepto, comensales, dias, fecha, numero, menu_principal in planes:
            f = Factura.objects.create(numero=numero, cliente=cliente,
                                       concepto=concepto,
                                       lugar='Bata', estado='PAGADA',
                                       fecha_emision=fecha)
            with suspender_recalculo_consumo():
                for i in range(dias):
                    LineaFactura.objects.create(
                        factura=f, fecha=fecha + timedelta(days=i),
                        comensales=comensales, menu=pausa,
                        precio=pausa.precio_comensal)
                    LineaFactura.objects.create(
                        factura=f, fecha=fecha + timedelta(days=i),
                        comensales=comensales, menu=menu_principal,
                        precio=menu_principal.precio_comensal)
            recalcular_consumo_factura(f)

        # --- Empleados y nóminas ----------------------------------------------
        datos_empleados = [
            ('Miguel Ángel Nsue', 'CHEF', 350000, 12000),
            ('Esther Mbomío', 'COCINERO', 250000, 8000),
            ('Juan Pablo Ekomo', 'CAMARERO', 200000, 7000),
            ('Rosa Nchama', 'AYUDANTE', 180000, 6000),
            ('Simón Bepe', 'MONTADOR', 180000, 6000),
            ('Lucía Asangono', 'CAJERO', 220000, 7000),
        ]
        empleados = [Empleado.objects.create(
            nombre=n, cargo=c, salario_base=Decimal(sb), tarifa_dia=Decimal(td))
            for n, c, sb, td in datos_empleados]

        nomina = NominaMensual.objects.create(mes=(hoy - timedelta(days=35)).month,
                                              anio=(hoy - timedelta(days=35)).year)
        LineaNominaMensual.objects.create(nomina=nomina, empleado=empleados[0],
                                          salario_base=empleados[0].salario_base,
                                          bonos=Decimal(30000))
        LineaNominaMensual.objects.create(nomina=nomina, empleado=empleados[1],
                                          salario_base=empleados[1].salario_base,
                                          deducciones=Decimal(10000))
        LineaNominaMensual.objects.create(nomina=nomina, empleado=empleados[2],
                                          salario_base=empleados[2].salario_base)

        nomina_ev = NominaEvento.objects.create(factura=f52,
                                                fecha=f52_fecha + timedelta(days=6),
                                                notas='Servicio FRS de 6 días')
        LineaNominaEvento.objects.create(nomina=nomina_ev, empleado=empleados[0],
                                         rol='Chef ejecutivo', dias=Decimal('6'),
                                         tarifa_dia=empleados[0].tarifa_dia)
        LineaNominaEvento.objects.create(nomina=nomina_ev, empleado=empleados[1],
                                         rol='Cocinera', dias=Decimal('6'),
                                         tarifa_dia=empleados[1].tarifa_dia)
        LineaNominaEvento.objects.create(nomina=nomina_ev, empleado=empleados[3],
                                         rol='Ayudante de cocina', dias=Decimal('4'),
                                         tarifa_dia=empleados[3].tarifa_dia)

        self.stdout.write('✔ Datos de ejemplo creados (clientes, facturas, '
                          'insumos, recetas, empleados, nóminas).')
