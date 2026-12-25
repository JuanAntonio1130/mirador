"""Motor común de generación de PDF con WeasyPrint y xhtml2pdf.

En Windows se usa xhtml2pdf para evitar dependencias nativas de GTK/Pango.
"""
import os
from io import BytesIO
from pathlib import Path

from django.conf import settings
from django.http import HttpResponse
from django.template.loader import render_to_string
from django.utils import timezone

from core.models import Empresa


_WINDOWS_PDF_FONTS_REGISTERED = False


def _register_windows_pdf_fonts():
    global _WINDOWS_PDF_FONTS_REGISTERED
    if _WINDOWS_PDF_FONTS_REGISTERED:
        return

    font_directory = Path(os.environ.get('WINDIR', r'C:\Windows')) / 'Fonts'
    regular_font = font_directory / 'arial.ttf'
    bold_font = font_directory / 'arialbd.ttf'
    if not regular_font.is_file() or not bold_font.is_file():
        raise RuntimeError('No se encontraron las fuentes Arial necesarias para el PDF.')

    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont

    pdfmetrics.registerFont(TTFont('MiradorSans', str(regular_font)))
    pdfmetrics.registerFont(TTFont('MiradorSans-Bold', str(bold_font)))
    pdfmetrics.registerFontFamily(
        'MiradorSans',
        normal='MiradorSans',
        bold='MiradorSans-Bold',
        italic='MiradorSans',
        boldItalic='MiradorSans-Bold',
    )
    _WINDOWS_PDF_FONTS_REGISTERED = True


def _renderizar_xhtml2pdf(html):
    from xhtml2pdf import pisa

    if os.name == 'nt':
        _register_windows_pdf_fonts()
    html = html.replace(
        'href="static/css/pdf.css"',
        'href="static/css/pdf_xhtml2pdf.css"',
    )
    salida = BytesIO()
    resultado = pisa.CreatePDF(
        html,
        dest=salida,
        path=str(settings.BASE_DIR),
        encoding='utf-8',
    )
    if resultado.err:
        raise RuntimeError(
            f'Falló la generación PDF alternativa con {resultado.err} error(es).'
        )
    return salida.getvalue()


def renderizar_pdf(request, plantilla, contexto, nombre_archivo):
    contexto.setdefault('empresa', Empresa.get_solo())
    contexto.setdefault('hoy', timezone.localdate())
    html = render_to_string(plantilla, contexto, request=request)
    if os.name == 'nt':
        documento = _renderizar_xhtml2pdf(html)
    else:
        try:
            from weasyprint import HTML
            documento = HTML(string=html, base_url=str(settings.BASE_DIR)).write_pdf()
        except OSError:
            documento = _renderizar_xhtml2pdf(html)

    respuesta = HttpResponse(documento, content_type='application/pdf')
    respuesta['Content-Disposition'] = f'inline; filename="{nombre_archivo}"'
    return respuesta
