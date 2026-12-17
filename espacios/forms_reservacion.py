"""Formulario de ReservarEspacioIH (caso de uso Reservar espacio)

Los campos no son obligatorios aquí porque el servicio es el que revisa
que estén llenos (A1) y así salen los mensajes de la especificación.
"""
from django import forms

from espacios.models import Tarifa


class FormularioReservacion(forms.Form):
    fecha = forms.DateField(
        label='Fecha', required=False,
        widget=forms.DateInput(attrs={'type': 'date', 'min': '2026-11-01', 'max': '2026-12-31'}),
    )
    hora_inicio = forms.TimeField(label='Hora inicial', required=False, widget=forms.TimeInput(attrs={'type': 'time'}))
    hora_fin = forms.TimeField(label='Hora final', required=False, widget=forms.TimeInput(attrs={'type': 'time'}))
    horario = forms.ChoiceField(label='Horario', required=False)  # solo si el precio es por día
    cantidad_personas = forms.IntegerField(label='Número de personas', required=False)

    def __init__(self, espacio, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.por_dia = espacio.tarifa.periodo == Tarifa.POR_DIA
        if self.por_dia:
            # por día se escoge un horario completo del espacio (D4)
            self.horarios = {str(h.pk): h for h in espacio.horarios.filter(disponible=True)}
            opciones = [('', 'Escoge un horario')] + [(pk, str(h)) for pk, h in self.horarios.items()]
            self.fields['horario'].choices = opciones
            del self.fields['hora_inicio']
            del self.fields['hora_fin']
        else:
            del self.fields['horario']

    def datos(self):
        """regresa los datos como los pide ReservarEspacioService"""
        datos = {
            'fecha': self.cleaned_data.get('fecha'),
            'cantidad_personas': self.cleaned_data.get('cantidad_personas'),
        }
        if self.por_dia:
            horario = self.horarios.get(self.cleaned_data.get('horario'))
            datos['hora_inicio'] = horario.hora_inicio if horario else None
            datos['hora_fin'] = horario.hora_fin if horario else None
        else:
            datos['hora_inicio'] = self.cleaned_data.get('hora_inicio')
            datos['hora_fin'] = self.cleaned_data.get('hora_fin')
        return datos

    def poner_errores(self, errores):
        """pasa los errores del servicio (dict campo -> mensaje) al formulario"""
        for campo, mensaje in errores.items():
            if campo in ('hora_inicio', 'hora_fin') and self.por_dia:
                campo = 'horario'
            if campo not in self.fields:
                campo = None  # 'horario' por hora y 'tarifa' salen arriba del formulario
            if mensaje not in self.errors.get(campo or '__all__', []):
                self.add_error(campo, mensaje)
