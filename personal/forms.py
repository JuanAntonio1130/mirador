from decimal import Decimal

from django import forms
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db.models import Q
from django.forms.models import BaseInlineFormSet

from personal.models import (Empleado, LineaNominaEvento, LineaNominaMensual,
                             NominaEvento, NominaMensual)


class EmpleadoForm(forms.ModelForm):
    class Meta:
        model = Empleado
        fields = ['nombre', 'cedula', 'cargo', 'cargo_detalle', 'salario_base',
                  'tarifa_dia', 'telefono', 'activo']
        widgets = {
            'nombre': forms.TextInput(attrs={'class': 'form-control'}),
            'cedula': forms.TextInput(attrs={'class': 'form-control'}),
            'cargo': forms.Select(attrs={'class': 'form-select'}),
            'cargo_detalle': forms.TextInput(attrs={'class': 'form-control'}),
            'salario_base': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01'}),
            'tarifa_dia': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01'}),
            'telefono': forms.TextInput(attrs={'class': 'form-control'}),
        }

    def clean_salario_base(self):
        salario = self.cleaned_data['salario_base']
        if salario < 0:
            raise ValidationError('El salario base no puede ser negativo.')
        return salario

    def clean_tarifa_dia(self):
        tarifa = self.cleaned_data['tarifa_dia']
        if tarifa < 0:
            raise ValidationError('La tarifa por día no puede ser negativa.')
        return tarifa


class NominaMensualForm(forms.ModelForm):
    mes = forms.TypedChoiceField(
        label='Mes',
        choices=[(i + 1, mes) for i, mes in enumerate(NominaMensual.MESES)],
        coerce=int,
        widget=forms.Select(attrs={'class': 'form-select'}),
    )
    anio = forms.IntegerField(
        label='Año',
        min_value=1900,
        max_value=9999,
        widget=forms.NumberInput(attrs={'class': 'form-control'}),
    )

    class Meta:
        model = NominaMensual
        fields = ['mes', 'anio', 'notas']
        widgets = {
            'notas': forms.Textarea(attrs={'class': 'form-control', 'rows': 2}),
        }


class EmpleadoUnicoFormSet(BaseInlineFormSet):
    def get_queryset(self):
        return super().get_queryset().select_related('empleado')

    def clean(self):
        super().clean()
        if any(
            errores and not self.forms[index].cleaned_data.get('DELETE')
            for index, errores in enumerate(self.errors)
        ):
            return

        empleados = set()
        for form in self.forms:
            if form.cleaned_data.get('DELETE'):
                continue
            empleado = form.cleaned_data.get('empleado')
            if empleado is None:
                continue
            if empleado.pk in empleados:
                raise ValidationError(
                    'No se puede incluir al mismo empleado más de una vez.'
                )
            empleados.add(empleado.pk)


class LineaNominaMensualForm(forms.ModelForm):
    class Meta:
        model = LineaNominaMensual
        fields = ['empleado', 'salario_base', 'bonos', 'deducciones']
        widgets = {
            'empleado': forms.Select(attrs={'class': 'form-select form-select-sm'}),
            'salario_base': forms.NumberInput(attrs={'class': 'form-control form-control-sm',
                                                     'step': '0.01'}),
            'bonos': forms.NumberInput(attrs={'class': 'form-control form-control-sm',
                                              'step': '0.01'}),
            'deducciones': forms.NumberInput(attrs={'class': 'form-control form-control-sm',
                                                    'step': '0.01'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        empleado_id = self.instance.empleado_id
        empleados = Empleado.objects.filter(activo=True)
        if empleado_id:
            empleados = Empleado.objects.filter(
                Q(activo=True) | Q(pk=empleado_id)
            )
        self.fields['empleado'].queryset = empleados
        for campo in ('salario_base', 'bonos', 'deducciones'):
            self.fields[campo].validators.append(MinValueValidator(Decimal('0')))

    def clean(self):
        data = super().clean()
        salario = data.get('salario_base')
        bonos = data.get('bonos')
        deducciones = data.get('deducciones')
        if (salario is not None and bonos is not None and deducciones is not None
                and deducciones > salario + bonos):
            self.add_error('deducciones', 'Las deducciones superan el importe bruto.')
        return data


def crear_formset_nomina_mensual(extra=0):
    return forms.inlineformset_factory(
        NominaMensual, LineaNominaMensual, form=LineaNominaMensualForm,
        formset=EmpleadoUnicoFormSet, extra=extra, can_delete=True)


NominaMensualFormSet = crear_formset_nomina_mensual()


class NominaEventoForm(forms.ModelForm):
    class Meta:
        model = NominaEvento
        fields = ['factura', 'fecha', 'notas']
        widgets = {
            'factura': forms.Select(attrs={'class': 'form-select'}),
            'fecha': forms.DateInput(
                format='%Y-%m-%d',
                attrs={'class': 'form-control', 'type': 'date'},
            ),
            'notas': forms.Textarea(attrs={'class': 'form-control', 'rows': 2}),
        }


class LineaNominaEventoForm(forms.ModelForm):
    class Meta:
        model = LineaNominaEvento
        fields = ['empleado', 'rol', 'dias', 'tarifa_dia']
        widgets = {
            'empleado': forms.Select(attrs={'class': 'form-select form-select-sm'}),
            'rol': forms.TextInput(attrs={'class': 'form-control form-control-sm'}),
            'dias': forms.NumberInput(attrs={'class': 'form-control form-control-sm',
                                             'step': '0.5', 'min': '0.5'}),
            'tarifa_dia': forms.NumberInput(attrs={'class': 'form-control form-control-sm',
                                                   'step': '0.01'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        empleado_id = self.instance.empleado_id
        empleados = Empleado.objects.filter(activo=True)
        if empleado_id:
            empleados = Empleado.objects.filter(
                Q(activo=True) | Q(pk=empleado_id)
            )
        self.fields['empleado'].queryset = empleados
        self.fields['empleado'].label_from_instance = (
            lambda e: f'{e.nombre} — {e.cargo_mostrar}')
        self.fields['dias'].validators.append(MinValueValidator(Decimal('0.5')))
        self.fields['tarifa_dia'].validators.append(MinValueValidator(Decimal('0')))

    def clean_dias(self):
        dias = self.cleaned_data['dias']
        if dias % Decimal('0.5'):
            raise ValidationError('Los días deben ser múltiplos de 0,5.')
        return dias


NominaEventoFormSet = forms.inlineformset_factory(
    NominaEvento, LineaNominaEvento, form=LineaNominaEventoForm,
    formset=EmpleadoUnicoFormSet, extra=4, can_delete=True)
