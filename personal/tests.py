from decimal import Decimal
from io import BytesIO

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from pypdf import PdfReader

from clientes.models import Cliente
from facturacion.models import Factura, LineaFactura
from inventario.models import ConsumoEvento, Insumo, Menu, RecetaDetalle
from inventario.services import (calcular_consumo_total,
                                 estimar_evento,
                                 recalcular_consumo_factura,
                                 suspender_recalculo_consumo)
from personal.forms import LineaNominaEventoForm
from personal.models import (Empleado, LineaNominaEvento, LineaNominaMensual,
                             NominaEvento, NominaMensual)


class NominaMensualTests(TestCase):
    def setUp(self):
        user_model = get_user_model()
        self.admin = user_model.objects.create_superuser(
            username='admin', email='admin@example.test', password='safe-test-password'
        )
        self.empleado = Empleado.objects.create(
            nombre='Empleado Activo',
            salario_base=Decimal('250000.00'),
            tarifa_dia=Decimal('8000.00'),
        )
        self.inactivo = Empleado.objects.create(
            nombre='Empleado Inactivo',
            salario_base=Decimal('180000.00'),
            activo=False,
        )
        self.client.force_login(self.admin)

    def test_new_nomina_prefills_active_employees_and_base_salary(self):
        response = self.client.get(reverse('personal:nomina_mensual_crear'))

        self.assertEqual(response.status_code, 200)
        forms = response.context['formset'].forms
        self.assertEqual(len(forms), 1)
        self.assertEqual(forms[0].initial['empleado'], self.empleado.pk)
        self.assertEqual(
            forms[0].initial['salario_base'], Decimal('250000.00')
        )
        self.assertContains(response, 'value="250000.00"')
        self.assertContains(response, 'Se precargan todos los empleados activos')

    def test_monthly_nomina_saves_prefilled_salary_and_rejects_duplicate_employee(self):
        url = reverse('personal:nomina_mensual_crear')
        valid_data = {
            'mes': '12',
            'anio': '2026',
            'notas': '',
            'lineas-TOTAL_FORMS': '1',
            'lineas-INITIAL_FORMS': '0',
            'lineas-MIN_NUM_FORMS': '0',
            'lineas-MAX_NUM_FORMS': '1000',
            'lineas-0-empleado': str(self.empleado.pk),
            'lineas-0-salario_base': '250000.00',
            'lineas-0-bonos': '15000.00',
            'lineas-0-deducciones': '5000.00',
        }

        response = self.client.post(url, valid_data)

        nomina = NominaMensual.objects.get(mes=12, anio=2026)
        linea = nomina.lineas.get()
        self.assertRedirects(
            response, reverse('personal:nomina_mensual_detalle', args=[nomina.pk])
        )
        self.assertEqual(linea.neto, Decimal('260000.00'))

        duplicate_data = {
            **valid_data,
            'mes': '11',
            'lineas-TOTAL_FORMS': '2',
            'lineas-1-empleado': str(self.empleado.pk),
            'lineas-1-salario_base': '250000.00',
            'lineas-1-bonos': '0',
            'lineas-1-deducciones': '0',
        }
        response = self.client.post(url, duplicate_data)

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'No se puede incluir al mismo empleado más de una vez.')
        self.assertFalse(NominaMensual.objects.filter(mes=11, anio=2026).exists())

    def test_deductions_cannot_exceed_gross_pay(self):
        response = self.client.post(reverse('personal:nomina_mensual_crear'), {
            'mes': '12',
            'anio': '2026',
            'notas': '',
            'lineas-TOTAL_FORMS': '1',
            'lineas-INITIAL_FORMS': '0',
            'lineas-MIN_NUM_FORMS': '0',
            'lineas-MAX_NUM_FORMS': '1000',
            'lineas-0-empleado': str(self.empleado.pk),
            'lineas-0-salario_base': '100000',
            'lineas-0-bonos': '0',
            'lineas-0-deducciones': '100001',
        })

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Las deducciones superan el importe bruto.')
        self.assertFalse(NominaMensual.objects.filter(mes=12, anio=2026).exists())

    def test_existing_inactive_employee_remains_editable(self):
        nomina = NominaMensual.objects.create(mes=12, anio=2025)
        LineaNominaMensual.objects.create(
            nomina=nomina,
            empleado=self.empleado,
            salario_base=self.empleado.salario_base,
        )
        self.empleado.activo = False
        self.empleado.save(update_fields=['activo'])

        response = self.client.get(
            reverse('personal:nomina_mensual_editar', args=[nomina.pk])
        )

        self.assertEqual(response.status_code, 200)
        empleado_field = response.context['formset'].forms[0].fields['empleado']
        self.assertTrue(empleado_field.queryset.filter(pk=self.empleado.pk).exists())

    def test_draft_nomina_can_copy_current_salaries_to_zero_lines(self):
        nomina = NominaMensual.objects.create(mes=12, anio=2025)
        linea = LineaNominaMensual.objects.create(
            nomina=nomina,
            empleado=self.empleado,
            salario_base=0,
        )
        detail_url = reverse('personal:nomina_mensual_detalle', args=[nomina.pk])

        detail_response = self.client.get(detail_url)
        self.assertContains(detail_response, 'Copiar salario actual a líneas en cero')
        response = self.client.post(
            reverse('personal:nomina_mensual_rellenar_salarios', args=[nomina.pk])
        )

        self.assertRedirects(response, detail_url)
        linea.refresh_from_db()
        self.assertEqual(linea.salario_base, Decimal('250000.00'))

    def test_closed_nomina_requires_reopening_before_edit(self):
        nomina = NominaMensual.objects.create(mes=12, anio=2025, estado='CERRADA')
        linea = LineaNominaMensual.objects.create(
            nomina=nomina,
            empleado=self.empleado,
            salario_base=0,
        )

        edit_response = self.client.get(
            reverse('personal:nomina_mensual_editar', args=[nomina.pk])
        )
        self.assertRedirects(
            edit_response,
            reverse('personal:nomina_mensual_detalle', args=[nomina.pk])
        )
        repair_response = self.client.post(
            reverse('personal:nomina_mensual_rellenar_salarios', args=[nomina.pk])
        )
        self.assertRedirects(
            repair_response,
            reverse('personal:nomina_mensual_detalle', args=[nomina.pk])
        )
        linea.refresh_from_db()
        self.assertEqual(linea.salario_base, Decimal('0.00'))

        state_url = reverse('personal:nomina_mensual_estado', args=[nomina.pk])
        self.assertEqual(self.client.get(state_url).status_code, 405)
        self.client.post(state_url)
        nomina.refresh_from_db()
        self.assertEqual(nomina.estado, 'BORRADOR')

    def test_event_days_must_be_half_day_increments(self):
        form = LineaNominaEventoForm(data={
            'empleado': self.empleado.pk,
            'rol': 'Cocinero',
            'dias': '0.6',
            'tarifa_dia': '8000',
        })

        self.assertFalse(form.is_valid())
        self.assertIn('dias', form.errors)

    def test_factura_actions_reject_get_requests(self):
        cliente = Cliente.objects.create(nombre='Cliente para acciones')
        factura = Factura.objects.create(
            cliente=cliente, concepto='Servicio', lugar='Bata'
        )

        response = self.client.get(
            reverse('facturacion:convertir', args=[factura.pk])
        )

        self.assertEqual(response.status_code, 405)
        factura.refresh_from_db()
        self.assertEqual(factura.estado, 'PROFORMA')

    def test_post_delete_removes_invoice_without_recalculating_cascade(self):
        cliente = Cliente.objects.create(nombre='Cliente para borrar')
        factura = Factura.objects.create(
            cliente=cliente, concepto='Servicio', lugar='Bata'
        )
        LineaFactura.objects.create(
            factura=factura, fecha='2026-12-01', comensales=1,
            precio=Decimal('500.00')
        )

        response = self.client.post(
            reverse('facturacion:borrar', args=[factura.pk])
        )

        self.assertRedirects(response, reverse('facturacion:lista'))
        self.assertFalse(Factura.objects.filter(pk=factura.pk).exists())


class InlineFormsetEditTests(TestCase):
    def setUp(self):
        user_model = get_user_model()
        admin = user_model.objects.create_superuser(
            username='admin', email='admin@example.test', password='safe-test-password'
        )
        self.client.force_login(admin)

    def _post_formset_update(self, response, prefix, fields, form_data):
        formset = response.context['formset']
        data = dict(form_data)
        management = formset.management_form
        for name in ('TOTAL_FORMS', 'INITIAL_FORMS', 'MIN_NUM_FORMS', 'MAX_NUM_FORMS'):
            data[f'{prefix}-{name}'] = str(management[name].value())
        for index, form in enumerate(formset.forms):
            for hidden in form.hidden_fields():
                data[hidden.html_name] = str(hidden.value() or '')
            for bound_field in form.visible_fields():
                if bound_field.name == 'DELETE':
                    continue
                if index == 0 and bound_field.name in fields:
                    value = fields[bound_field.name]
                else:
                    value = bound_field.value()
                if value is not None:
                    data[bound_field.html_name] = str(value)
        return data

    def test_existing_menu_recipe_can_be_updated(self):
        menu = Menu.objects.create(nombre='Menú a editar')
        insumo = Insumo.objects.create(nombre='Ingrediente para editar')
        receta = RecetaDetalle.objects.create(
            menu=menu, insumo=insumo, cantidad=Decimal('0.1000')
        )
        url = reverse('inventario:menu_editar', args=[menu.pk])
        response = self.client.get(url)

        self.assertContains(response, f'name="recetas-0-id" value="{receta.pk}"')
        data = self._post_formset_update(
            response,
            'recetas',
            {'insumo': insumo.pk, 'cantidad': '0.2500'},
            {
                'nombre': 'Menú a editar',
                'tipo': 'OTRO',
                'precio_comensal': '1200.00',
                'descripcion': '',
                'activo': 'on',
            },
        )
        response = self.client.post(url, data)

        self.assertRedirects(response, reverse('inventario:menus'))
        receta.refresh_from_db()
        self.assertEqual(receta.cantidad, Decimal('0.2500'))

    def test_existing_invoice_line_can_be_updated_and_date_inputs_are_iso(self):
        cliente = Cliente.objects.create(nombre='Cliente formset')
        factura = Factura.objects.create(
            cliente=cliente, concepto='Servicio original', lugar='Bata'
        )
        linea = LineaFactura.objects.create(
            factura=factura,
            fecha=timezone.localdate(),
            comensales=2,
            concepto_texto='Servicio',
            precio=Decimal('500.00'),
        )
        url = reverse('facturacion:editar', args=[factura.pk])
        response = self.client.get(url)

        self.assertContains(response, f'name="lineas-0-id" value="{linea.pk}"')
        self.assertContains(response, f'value="{timezone.localdate().isoformat()}"')
        data = self._post_formset_update(
            response,
            'lineas',
            {
                'fecha': timezone.localdate().isoformat(),
                'comensales': '2',
                'menu': '',
                'concepto_texto': 'Servicio',
                'precio': '725.00',
            },
            {
                'cliente': cliente.pk,
                'concepto': 'Servicio actualizado',
                'lugar': 'Bata',
                'estado': 'PROFORMA',
                'fecha_emision': timezone.localdate().isoformat(),
                'notas': '',
            },
        )
        response = self.client.post(url, data)

        self.assertRedirects(response, reverse('facturacion:detalle', args=[factura.pk]))
        linea.refresh_from_db()
        self.assertEqual(linea.precio, Decimal('725.00'))
        factura.refresh_from_db()
        self.assertEqual(factura.concepto, 'Servicio actualizado')

    def test_invoice_menu_prices_are_serialized_for_number_inputs(self):
        menu = Menu.objects.create(
            nombre='Menú con precio decimal', precio_comensal=Decimal('1234.56')
        )
        response = self.client.get(reverse('facturacion:crear'))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['menus_json'], [(menu.pk, '1234.56')])

    def test_existing_monthly_payroll_line_can_be_updated(self):
        empleado = Empleado.objects.create(
            nombre='Empleado mensual', salario_base=Decimal('70000.00')
        )
        nomina = NominaMensual.objects.create(mes=1, anio=2031)
        linea = LineaNominaMensual.objects.create(
            nomina=nomina, empleado=empleado, salario_base=Decimal('70000.00')
        )
        url = reverse('personal:nomina_mensual_editar', args=[nomina.pk])
        response = self.client.get(url)

        self.assertContains(response, f'name="lineas-0-id" value="{linea.pk}"')
        data = self._post_formset_update(
            response,
            'lineas',
            {
                'empleado': empleado.pk,
                'salario_base': '72000.00',
                'bonos': '0',
                'deducciones': '0',
            },
            {'mes': '1', 'anio': '2031', 'notas': 'Actualizada'},
        )
        response = self.client.post(url, data)

        self.assertRedirects(
            response, reverse('personal:nomina_mensual_detalle', args=[nomina.pk])
        )
        linea.refresh_from_db()
        self.assertEqual(linea.salario_base, Decimal('72000.00'))

    def test_existing_event_payroll_line_can_be_updated(self):
        cliente = Cliente.objects.create(nombre='Cliente nómina evento')
        factura = Factura.objects.create(
            cliente=cliente, concepto='Evento', lugar='Bata'
        )
        nomina = NominaEvento.objects.create(factura=factura)
        empleado = Empleado.objects.create(nombre='Empleado evento')
        linea = LineaNominaEvento.objects.create(
            nomina=nomina, empleado=empleado, rol='Cocinero',
            dias=1, tarifa_dia=Decimal('8000.00')
        )
        url = reverse('personal:nomina_evento_editar', args=[nomina.pk])
        response = self.client.get(url)

        self.assertContains(response, f'name="lineas-0-id" value="{linea.pk}"')
        data = self._post_formset_update(
            response,
            'lineas',
            {
                'empleado': empleado.pk,
                'rol': 'Jefe de cocina',
                'dias': '1.5',
                'tarifa_dia': '9000.00',
            },
            {'factura': factura.pk, 'fecha': '', 'notas': ''},
        )
        response = self.client.post(url, data)

        self.assertRedirects(
            response, reverse('personal:nomina_evento_detalle', args=[nomina.pk])
        )
        linea.refresh_from_db()
        self.assertEqual(linea.rol, 'Jefe de cocina')
        self.assertEqual(linea.dias, Decimal('1.5'))

class NominaMensualPdfTests(TestCase):
    def setUp(self):
        user_model = get_user_model()
        admin = user_model.objects.create_superuser(
            username='admin', email='admin@example.test', password='safe-test-password'
        )
        self.client.force_login(admin)

    def test_monthly_payroll_pdf_is_generated(self):
        empleado = Empleado.objects.create(
            nombre='Empleado PDF', salario_base=Decimal('70000.00')
        )
        nomina = NominaMensual.objects.create(mes=1, anio=2027)
        LineaNominaMensual.objects.create(
            nomina=nomina, empleado=empleado, salario_base=empleado.salario_base
        )

        response = self.client.get(
            reverse('personal:nomina_mensual_pdf', args=[nomina.pk])
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['Content-Type'], 'application/pdf')
        self.assertTrue(response.content.startswith(b'%PDF-'))
        text = ' '.join(
            page.extract_text() or ''
            for page in PdfReader(BytesIO(response.content)).pages
        ).replace('\n', ' ')
        self.assertIn('Empleado PDF', text)
        self.assertIn('70.000', text)
        self.assertIn('NÓMINA', text)

    def test_event_payroll_pdf_is_generated(self):
        cliente = Cliente.objects.create(nombre='Cliente PDF evento')
        factura = Factura.objects.create(
            cliente=cliente, concepto='Servicio', lugar='Bata'
        )
        LineaFactura.objects.create(
            factura=factura, fecha='2026-12-01', comensales=1,
            precio=Decimal('500.00')
        )
        nomina = NominaEvento.objects.create(factura=factura)
        empleado = Empleado.objects.create(nombre='Empleado evento PDF')
        LineaNominaEvento.objects.create(
            nomina=nomina, empleado=empleado, rol='Cocinero',
            dias=1, tarifa_dia=Decimal('70000.00')
        )

        response = self.client.get(
            reverse('personal:nomina_evento_pdf', args=[nomina.pk])
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['Content-Type'], 'application/pdf')
        self.assertTrue(response.content.startswith(b'%PDF-'))

    def test_invoice_pdf_is_generated(self):
        cliente = Cliente.objects.create(nombre='Cliente PDF factura')
        factura = Factura.objects.create(
            cliente=cliente, concepto='Servicio', lugar='Bata'
        )
        LineaFactura.objects.create(
            factura=factura, fecha='2026-12-01', comensales=1,
            precio=Decimal('500.00')
        )

        response = self.client.get(reverse('facturacion:pdf', args=[factura.pk]))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['Content-Type'], 'application/pdf')
        self.assertTrue(response.content.startswith(b'%PDF-'))


class MasterDataDeleteTests(TestCase):
    def setUp(self):
        user_model = get_user_model()
        self.admin = user_model.objects.create_superuser(
            username='admin', email='admin@example.test', password='safe-test-password'
        )
        self.client.force_login(self.admin)

    def test_employee_delete_is_post_only_and_protected_by_payroll_history(self):
        empleado = Empleado.objects.create(nombre='Empleado eliminable')
        url = reverse('personal:empleado_eliminar', args=[empleado.pk])

        self.assertEqual(self.client.get(url).status_code, 405)
        self.assertRedirects(self.client.post(url), reverse('personal:empleados'))
        self.assertFalse(Empleado.objects.filter(pk=empleado.pk).exists())

        nomina = NominaMensual.objects.create(mes=1, anio=2025)
        empleado_con_historial = Empleado.objects.create(
            nombre='Empleado con historial'
        )
        LineaNominaMensual.objects.create(
            nomina=nomina, empleado=empleado_con_historial
        )
        response = self.client.post(reverse(
            'personal:empleado_eliminar', args=[empleado_con_historial.pk]
        ))

        self.assertRedirects(response, reverse('personal:empleados'))
        self.assertTrue(Empleado.objects.filter(pk=empleado_con_historial.pk).exists())

    def test_client_delete_preserves_clients_with_invoices(self):
        cliente_libre = Cliente.objects.create(nombre='Cliente eliminable')
        response = self.client.post(
            reverse('clientes:eliminar', args=[cliente_libre.pk])
        )
        self.assertRedirects(response, reverse('clientes:lista'))
        self.assertFalse(Cliente.objects.filter(pk=cliente_libre.pk).exists())

        cliente_con_factura = Cliente.objects.create(nombre='Cliente con factura')
        Factura.objects.create(
            cliente=cliente_con_factura, concepto='Servicio', lugar='Bata'
        )
        response = self.client.post(
            reverse('clientes:eliminar', args=[cliente_con_factura.pk])
        )
        self.assertRedirects(response, reverse('clientes:lista'))
        self.assertTrue(Cliente.objects.filter(pk=cliente_con_factura.pk).exists())

    def test_ingredient_delete_preserves_recipe_references(self):
        insumo_libre = Insumo.objects.create(nombre='Insumo eliminable')
        response = self.client.post(
            reverse('inventario:insumo_eliminar', args=[insumo_libre.pk])
        )
        self.assertRedirects(response, reverse('inventario:insumos'))
        self.assertFalse(Insumo.objects.filter(pk=insumo_libre.pk).exists())

        insumo_con_receta = Insumo.objects.create(nombre='Insumo en receta')
        menu = Menu.objects.create(nombre='Menú con receta')
        RecetaDetalle.objects.create(
            menu=menu, insumo=insumo_con_receta, cantidad=Decimal('0.1000')
        )
        response = self.client.post(
            reverse('inventario:insumo_eliminar', args=[insumo_con_receta.pk])
        )
        self.assertRedirects(response, reverse('inventario:insumos'))
        self.assertTrue(Insumo.objects.filter(pk=insumo_con_receta.pk).exists())

    def test_menu_delete_preserves_invoice_references(self):
        menu_libre = Menu.objects.create(nombre='Menú eliminable')
        response = self.client.post(
            reverse('inventario:menu_eliminar', args=[menu_libre.pk])
        )
        self.assertRedirects(response, reverse('inventario:menus'))
        self.assertFalse(Menu.objects.filter(pk=menu_libre.pk).exists())

        menu_facturado = Menu.objects.create(nombre='Menú de factura')
        cliente = Cliente.objects.create(nombre='Cliente del menú')
        factura = Factura.objects.create(
            cliente=cliente, concepto='Servicio', lugar='Bata'
        )
        LineaFactura.objects.create(
            factura=factura, fecha='2026-12-01', comensales=1,
            menu=menu_facturado, precio=Decimal('500.00')
        )
        response = self.client.post(
            reverse('inventario:menu_eliminar', args=[menu_facturado.pk])
        )
        self.assertRedirects(response, reverse('inventario:menus'))
        self.assertTrue(Menu.objects.filter(pk=menu_facturado.pk).exists())


class ConsumoRecalculoTests(TestCase):
    def test_consumption_is_aggregated_with_decimal_precision(self):
        cliente = Cliente.objects.create(nombre='Cliente de prueba')
        factura = Factura.objects.create(
            cliente=cliente,
            concepto='Servicio de prueba',
            lugar='Bata',
        )
        insumo = Insumo.objects.create(
            nombre='Arroz de prueba',
            unidad='kg',
            costo_unitario=Decimal('1250.50'),
        )
        menu = Menu.objects.create(nombre='Menú de prueba')
        RecetaDetalle.objects.create(
            menu=menu, insumo=insumo, cantidad=Decimal('0.1250')
        )
        with suspender_recalculo_consumo():
            LineaFactura.objects.create(
                factura=factura, fecha='2026-12-01', comensales=8,
                menu=menu, precio=Decimal('1000.00')
            )
            LineaFactura.objects.create(
                factura=factura, fecha='2026-12-02', comensales=4,
                menu=menu, precio=Decimal('1000.00')
            )

        resultado = calcular_consumo_total(factura)

        self.assertEqual(resultado[0]['cantidad'], Decimal('1.500'))
        self.assertEqual(resultado[0]['costo'], Decimal('1875.75'))
        recalcular_consumo_factura(factura)
        self.assertEqual(
            ConsumoEvento.objects.get(factura=factura, insumo=insumo).costo,
            Decimal('1875.75')
        )

    def test_estimation_keeps_decimal_costs_and_rejects_invalid_counts(self):
        insumo = Insumo.objects.create(
            nombre='Pollo para estimar',
            unidad='kg',
            costo_unitario=Decimal('1250.50'),
        )
        menu = Menu.objects.create(
            nombre='Almuerzo para estimar',
            precio_comensal=Decimal('3000.00'),
        )
        RecetaDetalle.objects.create(
            menu=menu, insumo=insumo, cantidad=Decimal('0.1250')
        )

        resultado = estimar_evento(12, 2, [menu])

        self.assertEqual(resultado['insumos'][0]['cantidad'], Decimal('3.000'))
        self.assertEqual(resultado['costo_total'], Decimal('3751.50'))
        with self.assertRaises(ValueError):
            estimar_evento(0, 2, [menu])
