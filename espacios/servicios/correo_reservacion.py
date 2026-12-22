"""ServicioCorreo.enviarConfirmacionReservacion() de Reservar espacio

Lo demás de ServicioCorreo (el correo de verificación) está en cuentas/servicios/correo.py
Este lo puse aparte en espacios para no mover el archivo de Registrar usuario
"""
import logging

from django.conf import settings
from django.core.mail import send_mail
from django.utils import timezone

logger = logging.getLogger(__name__)

ASUNTO = 'Tu reservación en Reserva-Hub está confirmada'


def enviar_confirmacion_reservacion(reservacion):
    """manda el correo de confirmación al cliente. Regresa False si no se pudo (E3)"""
    inicio = timezone.localtime(reservacion.inicio)
    fin = timezone.localtime(reservacion.fin)
    cuerpo = (
        'Hola %s:\n\n'
        'Tu reservación quedó confirmada.\n\n'
        'Espacio: %s\n'
        'Dirección: %s\n'
        'Fecha: %s\n'
        'Horario: %s a %s\n'
        'Personas: %s\n'
        'Total: $%s\n\n'
        'Gracias por usar Reserva-Hub'
    ) % (
        reservacion.cliente.nombre,
        reservacion.espacio.nombre,
        reservacion.espacio.direccion,
        inicio.strftime('%d/%m/%Y'),
        inicio.strftime('%H:%M'),
        fin.strftime('%H:%M'),
        reservacion.cantidad_personas,
        format(reservacion.total, ',.2f'),
    )
    try:
        send_mail(ASUNTO, cuerpo, settings.DEFAULT_FROM_EMAIL, [reservacion.cliente.correo])
    except Exception:  # SMTP, red, etc.
        logger.exception('No se pudo mandar el correo de la reservación %s', reservacion.pk)
        return False
    return True
