from django import forms

from facturacion.models import Factura, LineaFactura, Pago


class FacturaForm(forms.ModelForm):
    class Meta:
        model = Factura
        fields = ['cliente', 'concepto', 'lugar', 'estado', 'fecha_emision', 'notas']
        widgets = {
            'cliente': forms.Select(attrs={'class': 'form-select'}),
            'concepto': forms.TextInput(attrs={'class': 'form-control',
                                               'placeholder': 'Ej.: PAUSA CAFÉ Y ALMUERZO'}),
            'lugar': forms.TextInput(attrs={'class': 'form-control'}),
            'estado': forms.Select(attrs={'class': 'form-select'}),
            'fecha_emision': forms.DateInput(
                format='%Y-%m-%d',
                attrs={'class': 'form-control', 'type': 'date'},
            ),
            'notas': forms.Textarea(attrs={'class': 'form-control', 'rows': 2}),
        }


class LineaFacturaForm(forms.ModelForm):
    class Meta:
        model = LineaFactura
        fields = ['fecha', 'comensales', 'menu', 'concepto_texto', 'precio']
        widgets = {
            'fecha': forms.DateInput(
                format='%Y-%m-%d',
                attrs={'class': 'form-control form-control-sm', 'type': 'date'},
            ),
            'comensales': forms.NumberInput(attrs={'class': 'form-control form-control-sm',
                                                   'min': '0'}),
            'menu': forms.Select(attrs={'class': 'form-select form-select-sm menu-select'}),
            'concepto_texto': forms.TextInput(attrs={'class': 'form-control form-control-sm',
                                                     'placeholder': 'Solo si no hay menú'}),
            'precio': forms.NumberInput(attrs={'class': 'form-control form-control-sm',
                                               'step': '0.01'}),
        }


class PagoForm(forms.ModelForm):
    class Meta:
        model = Pago
        fields = ['fecha', 'monto', 'metodo', 'referencia', 'notas']
        widgets = {
            'fecha': forms.DateInput(
                format='%Y-%m-%d',
                attrs={'class': 'form-control', 'type': 'date'},
            ),
            'monto': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01'}),
            'metodo': forms.Select(attrs={'class': 'form-select'}),
            'referencia': forms.TextInput(attrs={'class': 'form-control'}),
            'notas': forms.TextInput(attrs={'class': 'form-control'}),
        }


LineaFormSet = forms.inlineformset_factory(
    Factura, LineaFactura, form=LineaFacturaForm, extra=6, can_delete=True)
