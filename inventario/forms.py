from django import forms

from inventario.models import Insumo, Menu, RecetaDetalle


class InsumoForm(forms.ModelForm):
    class Meta:
        model = Insumo
        fields = ['nombre', 'categoria', 'unidad', 'costo_unitario', 'activo']
        widgets = {
            'nombre': forms.TextInput(attrs={'class': 'form-control'}),
            'categoria': forms.Select(attrs={'class': 'form-select'}),
            'unidad': forms.Select(attrs={'class': 'form-select'}),
            'costo_unitario': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01'}),
        }


class MenuForm(forms.ModelForm):
    class Meta:
        model = Menu
        fields = ['nombre', 'tipo', 'precio_comensal', 'descripcion', 'activo']
        widgets = {
            'nombre': forms.TextInput(attrs={'class': 'form-control'}),
            'tipo': forms.Select(attrs={'class': 'form-select'}),
            'precio_comensal': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01'}),
            'descripcion': forms.Textarea(attrs={'class': 'form-control', 'rows': 2}),
        }


class RecetaDetalleForm(forms.ModelForm):
    class Meta:
        model = RecetaDetalle
        fields = ['insumo', 'cantidad']
        widgets = {
            'insumo': forms.Select(attrs={'class': 'form-select form-select-sm insumo-select'}),
            'cantidad': forms.NumberInput(attrs={'class': 'form-control form-control-sm',
                                                 'step': '0.0001'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['insumo'].queryset = Insumo.objects.filter(activo=True)
        self.fields['insumo'].label_from_instance = (
            lambda i: f'{i.nombre} ({i.unidad})')


RecetaFormSet = forms.inlineformset_factory(
    Menu, RecetaDetalle, form=RecetaDetalleForm, extra=3, can_delete=True)
