"""Borra de Google Calendar el evento de una reservacion cancelada (Cancelar reserva)"""
import logging

from django.conf import settings

from espacios.servicios import google_calendar

logger = logging.getLogger(__name__)


def eliminar_evento(id_calendario, id_evento):
    """elimina el evento. Si Google no responde lanza CalendarioNoDisponible (E2)

    Si el evento ya no existe (404 o 410) se toma como borrado
    """
    if not settings.GOOGLE_CALENDAR_CREDENCIALES:
        logger.error('GOOGLE_CALENDAR_CREDENCIALES no está definida')
        raise google_calendar.CalendarioNoDisponible()
    try:
        google_calendar._cliente().events().delete(
            calendarId=id_calendario, eventId=id_evento,
        ).execute()
    except Exception as error:  # red, tiempo de espera, sin permiso...
        estado = getattr(getattr(error, 'resp', None), 'status', None)
        if estado in (404, 410):
            return
        logger.exception('No se pudo eliminar el evento %s de Google Calendar', id_evento)
        raise google_calendar.CalendarioNoDisponible() from error