"""Correo de confirmacion de cancelacion para el Cliente y la Empresa (Cancelar reserva)"""
import logging

from django.conf import settings
from django.core.mail import send_mail
from django.utils import timezone

logger = logging.getLogger(__name__)

ASUNTO = 'Reservación cancelada en Reserva-Hub'


def enviar_confirmacion_cancelacion(reservacion, reembolso):
    """manda el correo a las dos partes. Regresa False si alguno falla (E3)"""
    inicio = timezone.localtime(reservacion.inicio)
    fin = timezone.localtime(reservacion.fin)
    destinatarios = []
    if reservacion.cliente_id:
        destinatarios.append((reservacion.cliente.nombre, reservacion.cliente.correo))
    usuario_empresa = reservacion.espacio.empresa.usuario
    destinatarios.append((usuario_empresa.nombre, usuario_empresa.correo))

    todo_bien = True
    for nombre, correo in destinatarios:
        cuerpo = (
            'Hola %s:\n\n'
            'La siguiente reservación fue cancelada.\n\n'
            'Espacio: %s\n'
            'Fecha: %s\n'
            'Horario: %s a %s\n'
            'Personas: %s\n'
            'Reembolso simulado: $%s MXN\n\n'
            'Reserva-Hub'
        ) % (
            nombre, reservacion.espacio.nombre, inicio.strftime('%d/%m/%Y'),
            inicio.strftime('%H:%M'), fin.strftime('%H:%M'),
            reservacion.cantidad_personas, format(reembolso, ',.2f'),
        )
        try:
            send_mail(ASUNTO, cuerpo, settings.DEFAULT_FROM_EMAIL, [correo])
        except Exception:  # SMTP, red, etc.
            logger.exception('No se pudo mandar el correo de cancelación a %s', correo)
            todo_bien = False
    return todo_bien