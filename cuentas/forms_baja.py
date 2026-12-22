"""Formulario de confirmación para eliminar la cuenta propia."""
from django import forms


class FormularioEliminarCuenta(forms.Form):
    password = forms.CharField(
        label='Contraseña', strip=False,
        widget=forms.PasswordInput(attrs={'autocomplete': 'current-password'}),
        error_messages={'required': 'Ingresa tu contraseña para confirmar.'},
    )
