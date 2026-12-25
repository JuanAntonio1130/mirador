from django.test import RequestFactory, SimpleTestCase
from django.utils import timezone

from reportes.views import _mes_anio


class ReportPeriodTests(SimpleTestCase):
    def test_invalid_month_or_year_falls_back_to_current_period(self):
        hoy = timezone.localdate()
        request = RequestFactory().get('/reportes/', {'mes': '13', 'anio': '0'})

        desde, hasta, mes, anio, _nombre = _mes_anio(request)

        self.assertEqual((mes, anio), (hoy.month, hoy.year))
        self.assertEqual(desde.year, hoy.year)
        self.assertEqual(desde.month, hoy.month)
        self.assertEqual(hasta.year, hoy.year)
        self.assertEqual(hasta.month, hoy.month)
