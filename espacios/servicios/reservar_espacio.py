"""ReservarEspacioService del caso de uso Reservar espacio

Como en el diagrama de clases:
- obtenerEspacio()          -> obtener_espacio()
- validarDatos()            -> validar_datos()
- verificarDisponibilidad() -> verificar_conflictos() (otras reservaciones) y verificar_disponibilidad()
- calcularTotal()           -> calcular_total()
- crearReservacion()        -> crear_reservacion()
EspacioRepository, ReservacionRepository y ConexionBD -> ORM de Django
"""
from datetime import datetime
from decimal import Decimal

from django.db import transaction
from django.utils import timezone

from espacios.models import Espacio, HorarioDisponible, Reservacion, Tarifa
from espacios.servicios import correo_reservacion, google_calendar, pago_simulado

MENSAJES = {
    'faltan_datos': 'Llena los campos obligatorios',
    'fecha_horario': 'Revisa la fecha y el horario que escogiste',
    'personas': 'El número de personas debe ser de 1 a %d',
    'ya_reservado': 'Ese horario ya está reservado. Escoge otro',
    'ocupado_calendario': 'Ese horario no está disponible. Escoge otro',
    'ya_no_disponible': 'Ese horario ya no está disponible. Escoge otro',
    'no_disponible': 'El espacio que buscas ya no está disponible',
    'por_semana': 'Este espacio todavía no se puede reservar por semana',
    'error': 'No se pudo hacer la reservación. Inténtalo más tarde',
    'error_calendario': 'No se pudo revisar el calendario del espacio. Inténtalo más tarde',
    'confirmada': 'Tu reservación se hizo correctamente',
    'sin_correo': 'Tu reservación se hizo correctamente, pero no pudimos mandarte el correo de confirmación',
}

# lunes = 0 ... domingo = 6, igual que date.weekday()
DIAS = [clave for clave, _ in HorarioDisponible.DIAS]


class EspacioNoDisponible(Exception):
    """A8: el espacio ya no está publicado"""


class DatosInvalidos(Exception):
    """A1, A2 y A3. `errores` es un dict campo -> mensaje"""

    def __init__(self, errores):
        super().__init__(errores)
        self.errores = errores


class HorarioNoDisponible(Exception):
    """A4, A5 y A6: el horario choca con algo"""


class ErrorCalendario(Exception):
    """E2: Google Calendar no responde (o la empresa no tiene calendario)"""


def obtener_espacio(id_espacio, bloquear=False):
    """obtenerEspacio(): el espacio publicado con su tarifa y horarios (A8)"""
    consulta = Espacio.objects.select_for_update() if bloquear else Espacio.objects.all()
    espacio = consulta.filter(pk=id_espacio, estado=Espacio.PUBLICADO).first()
    if espacio is None:
        raise EspacioNoDisponible()
    return espacio


def horarios_del_dia(espacio, fecha):
    """horarios disponibles del espacio para el día de la semana de esa fecha"""
    return [h for h in espacio.horarios.all() if h.disponible and h.dia == DIAS[fecha.weekday()]]


def validar_datos(espacio, datos, ahora=None):
    """validarDatos(): revisa los datos y regresa (inicio, fin) como fecha y hora

    `datos` es un dict con fecha, hora_inicio, hora_fin y cantidad_personas
    """
    # A1: campos vacíos
    campos = ('fecha', 'hora_inicio', 'hora_fin', 'cantidad_personas')
    vacios = [campo for campo in campos if datos.get(campo) in (None, '')]
    if vacios:
        raise DatosInvalidos({campo: MENSAJES['faltan_datos'] for campo in vacios})

    fecha = datos['fecha']
    hora_inicio = datos['hora_inicio']
    hora_fin = datos['hora_fin']
    personas = datos['cantidad_personas']
    errores = {}

    # A2: fecha y horario
    zona = timezone.get_current_timezone()
    inicio = timezone.make_aware(datetime.combine(fecha, hora_inicio), zona)
    fin = timezone.make_aware(datetime.combine(fecha, hora_fin), zona)
    ahora = ahora or timezone.now()
    if fecha < google_calendar.PRIMER_DIA or fecha > google_calendar.ULTIMO_DIA:
        errores['horario'] = MENSAJES['fecha_horario']  # fuera del 1/11 al 31/12
    elif inicio <= ahora:
        errores['horario'] = MENSAJES['fecha_horario']  # ya pasó
    elif hora_fin <= hora_inicio:
        errores['horario'] = MENSAJES['fecha_horario']  # la hora final es antes que la inicial
    elif not cabe_en_horario(espacio, fecha, hora_inicio, hora_fin):
        errores['horario'] = MENSAJES['fecha_horario']  # no cabe en los horarios del espacio

    # A3: número de personas
    if personas < 1 or personas > espacio.capacidad:
        errores['cantidad_personas'] = MENSAJES['personas'] % espacio.capacidad

    if errores:
        raise DatosInvalidos(errores)
    return inicio, fin


def cabe_en_horario(espacio, fecha, hora_inicio, hora_fin):
    """True si el horario escogido queda dentro de un horario del espacio

    Si el precio es por día tiene que ser el horario completo de ese día
    """
    por_dia = espacio.tarifa.periodo == Tarifa.POR_DIA
    for horario in horarios_del_dia(espacio, fecha):
        if por_dia:
            if horario.hora_inicio == hora_inicio and horario.hora_fin == hora_fin:
                return True
        elif horario.hora_inicio <= hora_inicio and hora_fin <= horario.hora_fin:
            return True
    return False


def verificar_conflictos(espacio, inicio, fin):
    """verificarConflictos(): True si ya hay otra reservación vigente en ese horario (A4)"""
    return Reservacion.objects.filter(
        espacio=espacio, estado__in=Reservacion.ESTADOS_VIGENTES, inicio__lt=fin, fin__gt=inicio,
    ).exists()


def verificar_disponibilidad(espacio, inicio, fin):
    """verificarDisponibilidad(): que no choque con otra reservación (A4) ni con Google Calendar (A5)"""
    if verificar_conflictos(espacio, inicio, fin):
        raise HorarioNoDisponible(MENSAJES['ya_reservado'])

    id_calendario = espacio.empresa.id_calendario
    if not id_calendario:  # la empresa no vinculó su calendario
        raise ErrorCalendario()
    try:
        libre = google_calendar.verificar_disponibilidad(id_calendario, inicio, fin)
    except (google_calendar.CalendarioNoDisponible, google_calendar.CalendarioSinAcceso):
        raise ErrorCalendario()
    if not libre:
        raise HorarioNoDisponible(MENSAJES['ocupado_calendario'])


def calcular_total(espacio, inicio, fin):
    """calcularTotal(): por hora es precio x horas, por día es el precio del día"""
    tarifa = espacio.tarifa
    if tarifa.periodo == Tarifa.POR_HORA:
        horas = Decimal((fin - inicio).total_seconds()) / Decimal(3600)
        return (tarifa.precio * horas).quantize(Decimal('0.01'))
    if tarifa.periodo == Tarifa.POR_DIA:
        return tarifa.precio
    # por semana todavía no está definido en la especificación
    raise DatosInvalidos({'tarifa': MENSAJES['por_semana']})


def revisar(id_espacio, datos, ahora=None):
    """paso 4: revisa todo y regresa (espacio, inicio, fin, total) para "Revisar y pagar" """
    espacio = obtener_espacio(id_espacio)
    inicio, fin = validar_datos(espacio, datos, ahora)
    verificar_disponibilidad(espacio, inicio, fin)
    return espacio, inicio, fin, calcular_total(espacio, inicio, fin)


def crear_reservacion(id_espacio, datos, cliente, ahora=None):
    """crearReservacion(): paso 6

    Todo va en una transacción: si falla la base de datos (E1) o Google Calendar (E2)
    no se guarda nada ni se hace el pago. El correo se manda al final (E3).
    Regresa (reservacion, correo_enviado)
    """
    with transaction.atomic():
        espacio = obtener_espacio(id_espacio, bloquear=True)  # bloquea el espacio (A6)
        inicio, fin = validar_datos(espacio, datos, ahora)

        # A6: alguien reservó el mismo horario mientras el cliente revisaba
        if verificar_conflictos(espacio, inicio, fin):
            raise HorarioNoDisponible(MENSAJES['ya_no_disponible'])

        total = calcular_total(espacio, inicio, fin)
        reservacion = Reservacion(
            espacio=espacio, cliente=cliente, inicio=inicio, fin=fin,
            cantidad_personas=datos['cantidad_personas'], total=total,
        )
        reservacion.confirmar()
        reservacion.save()  # guardarReservacion

        try:
            reservacion.id_evento = google_calendar.crear_evento(espacio.empresa.id_calendario, reservacion)
        except (google_calendar.CalendarioNoDisponible, google_calendar.CalendarioSinAcceso):
            raise ErrorCalendario()  # al salir con error se deshace lo guardado
        reservacion.save(update_fields=['id_evento'])

        pago_simulado.procesar_pago(total)

    correo_enviado = correo_reservacion.enviar_confirmacion_reservacion(reservacion)
    return reservacion, correo_enviado
