"""CancelarReservacionService del caso de uso Cancelar reserva

- obtener_reservacion()   -> busca la reservacion solo si es del usuario (Cliente) o de un espacio de su Empresa
- validar_cancelable()    -> A2 (ya inicio o finalizo) y A3 (ya cancelada)
- calcular_reembolso()    -> A4: con menos de 24 horas no hay reembolso
- cancelar_reservacion()  -> pasos 5 a 8
Repositorios y ConexionBD -> ORM de Django

Si Google Calendar falla (E2) la reservacion igual se cancela y se deja su `id_evento`
guardado: una reservacion cancelada con id_evento es un evento pendiente de borrar a mano.
"""
import logging
from collections import namedtuple
from datetime import timedelta
from decimal import Decimal

from django.db import DatabaseError, transaction
from django.utils import timezone

from espacios.models import Reservacion
from espacios.servicios import calendario_cancelacion, correo_cancelacion, google_calendar

logger = logging.getLogger(__name__)

HORAS_PARA_REEMBOLSO = 24

MENSAJES = {
    'confirmar': (
        '¿Seguro que deseas cancelar tu reservación en «%s» para el %s de %s a %s? '
        'Esta acción no se puede deshacer'
    ),
    'con_reembolso': 'Se te reembolsarán $%s MXN (reembolso simulado)',
    'sin_reembolso': 'De acuerdo con las políticas del espacio, esta cancelación no aplica para reembolso',
    'cancelada': 'La reservación se ha cancelado correctamente',
    'ya_inicio': 'No es posible cancelar una reservación que ya inició o finalizó',
    'ya_cancelada': 'Esta reservación ya se encuentra cancelada',
    'error': 'No se pudo cancelar la reservación. Inténtalo más tarde',
    'error_calendario': (
        'La reservación se canceló, pero no se pudo actualizar Google Calendar. '
        'Sincroniza tu calendario manualmente'
    ),
    'error_correo': 'La reservación se canceló correctamente, pero no pudimos enviar el correo de confirmación',
}

POLITICAS = (
    'Las reservaciones no se pueden modificar ni reagendar: para hacer un cambio, cancela y genera una nueva. '
    'Si cancelas con al menos %d horas de anticipación se reembolsa el total pagado (reembolso simulado); '
    'con menos anticipación no hay reembolso.'
) % HORAS_PARA_REEMBOLSO


class ReservacionNoEncontrada(Exception):
    """no existe o no es del usuario"""


class ReservacionYaCancelada(Exception):
    """A3"""


class ReservacionYaIniciada(Exception):
    """A2: ya inicio, ya termino o esta finalizada"""


Resultado = namedtuple('Resultado', 'reservacion reembolso calendario_actualizado correo_enviado')


def reservaciones_de(usuario):
    """Cliente: las suyas. Empresa: las de sus espacios"""
    consulta = Reservacion.objects.select_related('espacio', 'espacio__empresa__usuario', 'cliente')
    if usuario.es_empresa:
        empresa = getattr(usuario, 'empresa', None)
        if empresa is None:
            return consulta.none()
        return consulta.filter(espacio__empresa=empresa)
    return consulta.filter(cliente=usuario)


def obtener_reservacion(id_reservacion, usuario):
    reservacion = reservaciones_de(usuario).filter(pk=id_reservacion).first()
    if reservacion is None:
        raise ReservacionNoEncontrada()
    return reservacion


def validar_cancelable(reservacion, ahora=None):
    ahora = ahora or timezone.now()
    if reservacion.estado == Reservacion.CANCELADA:
        raise ReservacionYaCancelada()
    if reservacion.estado not in Reservacion.ESTADOS_VIGENTES or reservacion.inicio <= ahora:
        raise ReservacionYaIniciada()


def es_cancelable(reservacion, ahora=None):
    try:
        validar_cancelable(reservacion, ahora)
    except (ReservacionYaCancelada, ReservacionYaIniciada):
        return False
    return True


def calcular_reembolso(reservacion, ahora=None):
    """total pagado si faltan 24 horas o mas; si no, cero (A4)"""
    ahora = ahora or timezone.now()
    if reservacion.inicio - ahora >= timedelta(hours=HORAS_PARA_REEMBOLSO):
        return reservacion.total or Decimal('0.00')
    return Decimal('0.00')


def detalle_reembolso(reembolso):
    if reembolso > 0:
        return MENSAJES['con_reembolso'] % format(reembolso, ',.2f')
    return MENSAJES['sin_reembolso']


def mensaje_confirmacion(reservacion):
    inicio = timezone.localtime(reservacion.inicio)
    fin = timezone.localtime(reservacion.fin)
    return MENSAJES['confirmar'] % (
        reservacion.espacio.nombre, inicio.strftime('%d/%m/%Y'),
        inicio.strftime('%H:%M'), fin.strftime('%H:%M'),
    )


def _quitar_evento(reservacion):
    """paso 8: True si el calendario quedo actualizado"""
    if not reservacion.id_evento:
        return True  # reservacion hecha desde el admin, no tiene evento
    id_calendario = reservacion.espacio.empresa.id_calendario
    if not id_calendario:
        return False
    try:
        calendario_cancelacion.eliminar_evento(id_calendario, reservacion.id_evento)
    except (google_calendar.CalendarioNoDisponible, google_calendar.CalendarioSinAcceso):
        return False  # E2: se conserva id_evento como pendiente
    reservacion.id_evento = ''
    try:
        reservacion.save(update_fields=['id_evento'])
    except DatabaseError:
        logger.exception('No se pudo limpiar id_evento de la reservación %s', reservacion.pk)
    return True


def cancelar_reservacion(id_reservacion, usuario, ahora=None):
    """pasos 5 a 8. Lo de la base de datos va en una transaccion (E1);
    Google Calendar y el correo se hacen despues (E2 y E3)"""
    ahora = ahora or timezone.now()
    with transaction.atomic():
        if not reservaciones_de(usuario).filter(pk=id_reservacion).exists():
            raise ReservacionNoEncontrada()
        reservacion = Reservacion.objects.select_for_update().get(pk=id_reservacion)
        validar_cancelable(reservacion, ahora)  # se revisa otra vez (A2, A3)
        reembolso = calcular_reembolso(reservacion, ahora)
        reservacion.cancelar(reembolso, ahora)
        reservacion.save(update_fields=['estado', 'reembolso', 'cancelada_en'])

    calendario_ok = _quitar_evento(reservacion)
    correo_ok = correo_cancelacion.enviar_confirmacion_cancelacion(reservacion, reembolso)
    return Resultado(reservacion, reembolso, calendario_ok, correo_ok)