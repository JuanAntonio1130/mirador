"""Formularios del núcleo: acceso, empresa y usuarios."""
from django import forms
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm
from django.contrib.auth.models import User

from core.models import Empresa


class LoginForm(AuthenticationForm):
    username = forms.CharField(label='Usuario', widget=forms.TextInput(attrs={
        'class': 'form-control form-control-lg', 'autofocus': True,
        'placeholder': 'Nombre de usuario'}))
    password = forms.CharField(label='Contraseña', widget=forms.PasswordInput(attrs={
        'class': 'form-control form-control-lg', 'placeholder': '••••••••'}))


class EmpresaForm(forms.ModelForm):
    class Meta:
        model = Empresa
        fields = ['nombre_comercial', 'telefono', 'ubicacion', 'direccion',
                  'moneda', 'margen_sugerido', 'logo', 'sello', 'firma']
        widgets = {
            'nombre_comercial': forms.TextInput(attrs={'class': 'form-control'}),
            'telefono': forms.TextInput(attrs={'class': 'form-control'}),
            'ubicacion': forms.TextInput(attrs={'class': 'form-control'}),
            'direccion': forms.TextInput(attrs={'class': 'form-control'}),
            'moneda': forms.TextInput(attrs={'class': 'form-control'}),
            'margen_sugerido': forms.NumberInput(attrs={'class': 'form-control',
                                                        'step': '0.05', 'min': '0'}),
        }


class UsuarioForm(UserCreationForm):
    """Creación de usuarios con grupos (roles) — solo para Administrador."""
    grupos = forms.ModelMultipleChoiceField(
        required=False,
        queryset=None,
        label='Roles (grupos)',
        widget=forms.CheckboxSelectMultiple,
    )
    first_name = forms.CharField(label='Nombre', max_length=60)

    class Meta:
        model = User
        fields = ['username', 'first_name', 'email', 'password1', 'password2', 'grupos']

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        from django.contrib.auth.models import Group
        self.fields['grupos'].queryset = Group.objects.exclude(name='Administrador')
        self.fields['username'].widget.attrs.update({'class': 'form-control'})
        self.fields['first_name'].widget.attrs.update({'class': 'form-control'})
        self.fields['email'].widget.attrs.update({'class': 'form-control'})
        self.fields['password1'].widget.attrs.update({'class': 'form-control'})
        self.fields['password2'].widget.attrs.update({'class': 'form-control'})


class UsuarioEdicionForm(forms.Form):
    """Edición de usuario existente: datos, contraseña opcional y grupos."""
    first_name = forms.CharField(label='Nombre', max_length=60,
                                 widget=forms.TextInput(attrs={'class': 'form-control'}))
    email = forms.EmailField(required=False, label='Correo',
                             widget=forms.EmailInput(attrs={'class': 'form-control'}))
    password1 = forms.CharField(label='Nueva contraseña (opcional)', required=False,
                                widget=forms.PasswordInput(attrs={'class': 'form-control'}))
    password2 = forms.CharField(label='Repetir contraseña', required=False,
                                widget=forms.PasswordInput(attrs={'class': 'form-control'}))
    activo = forms.BooleanField(label='Activo', required=False)
    grupos = forms.ModelMultipleChoiceField(
        required=False, queryset=None, label='Roles (grupos)',
        widget=forms.CheckboxSelectMultiple)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        from django.contrib.auth.models import Group
        self.fields['grupos'].queryset = Group.objects.exclude(name='Administrador')

    def clean(self):
        data = super().clean()
        p1, p2 = data.get('password1'), data.get('password2')
        if p1 or p2:
            if p1 != p2:
                raise forms.ValidationError('Las contraseñas no coinciden.')
            if len(p1) < 8:
                raise forms.ValidationError('La contraseña debe tener al menos 8 caracteres.')
        return data


class CambiarPasswordForm(forms.Form):
    """Cambio de contraseña propia."""
    actual = forms.CharField(label='Contraseña actual',
                             widget=forms.PasswordInput(attrs={'class': 'form-control'}))
    nueva1 = forms.CharField(label='Nueva contraseña (mín. 8)',
                             widget=forms.PasswordInput(attrs={'class': 'form-control'}))
    nueva2 = forms.CharField(label='Repetir nueva contraseña',
                             widget=forms.PasswordInput(attrs={'class': 'form-control'}))

    def __init__(self, user, *args, **kwargs):
        self.user = user
        super().__init__(*args, **kwargs)

    def clean_actual(self):
        from django.contrib.auth import authenticate
        if not self.user.check_password(self.cleaned_data['actual']):
            raise forms.ValidationError('La contraseña actual no es correcta.')
        return self.cleaned_data['actual']

    def clean(self):
        data = super().clean()
        if data.get('nueva1') != data.get('nueva2'):
            raise forms.ValidationError('Las contraseñas nuevas no coinciden.')
        if data.get('nueva1') and len(data['nueva1']) < 8:
            raise forms.ValidationError('La contraseña debe tener al menos 8 caracteres.')
        return data
