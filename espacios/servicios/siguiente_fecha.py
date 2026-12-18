"""Verificar siguiente fecha disponible (parche de Publicar espacio, iteración 2)

Busca en el Google Calendar de la Empresa, desde hoy hasta el 31/12/2026, el primer
día que tenga libre el horario de 9:00 a 18:00. Se usa para proponer el primer horario
en "Precio y disponibilidad" y la fila nueva de "+ Añadir horario".
"""
from datetime import datetime, time, timedelta

from django.utils import timezone

from espacios.servicios import google_calendar

MENSAJES = {
    'siguiente': 'Siguiente fecha disponible: %s',
    'sin_fechas': 'No encontramos fechas libres en tu calendario hasta el 31 de diciembre. Escribe el horario manualmente',
    'error': 'No se pudo revisar tu calendario. Escribe el horario manualmente o inténtalo más tarde',
}

DIAS = ['lunes', 'martes', 'miércoles', 'jueves', 'viernes', 'sábado', 'domingo']
MESES = [
    'enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio', 'julio',
    'agosto', 'septiembre', 'octubre', 'noviembre', 'diciembre',
]


def fecha_con_texto(fecha):
    """1/12/2026 -> 'martes 1 de diciembre de 2026'"""
    return '%s %d de %s de %d' % (DIAS[fecha.weekday()], fecha.day, MESES[fecha.month - 1], fecha.year)


def buscar_siguiente_fecha(id_calendario, excluir_dias=(), ahora=None):
    """Regresa la siguiente fecha libre de 9:00 a 18:00, o None si no hay ninguna (A1)

    `excluir_dias` son los días de la semana que ya están en la lista ('martes', ...).
    Si Google Calendar falla se deja pasar la excepción (E1).
    """
    ahora = timezone.localtime(ahora or timezone.now())
    hoy = ahora.date()
    if ahora.time() >= google_calendar.HORA_INICIO_SUGERIDA:
        hoy += timedelta(days=1)  # hoy ya empezó el horario, se busca desde mañana
    desde = max(hoy, google_calendar.PRIMER_DIA)
    if desde > google_calendar.ULTIMO_DIA:
        return None

    zona = timezone.get_current_timezone()
    inicio = timezone.make_aware(datetime.combine(desde, time.min), zona)
    fin = timezone.make_aware(datetime.combine(google_calendar.ULTIMO_DIA + timedelta(days=1), time.min), zona)
    ocupados = google_calendar.consultar_eventos(id_calendario, inicio, fin)

    dia = desde
    while dia <= google_calendar.ULTIMO_DIA:
        if google_calendar.NOMBRE_DE_DIA[dia.weekday()] not in excluir_dias:
            abre = timezone.make_aware(datetime.combine(dia, google_calendar.HORA_INICIO_SUGERIDA), zona)
            cierra = timezone.make_aware(datetime.combine(dia, google_calendar.HORA_FIN_SUGERIDA), zona)
            choca = any(abre < fin_evento and inicio_evento < cierra for inicio_evento, fin_evento in ocupados)
            if not choca:
                return dia
        dia += timedelta(days=1)
    return None


def sugerir_horario(id_calendario, excluir_dias=(), ahora=None):
    """Regresa (horario, mensaje, tipo_de_aviso) para la pantalla "Precio y disponibilidad"

    Si no hay fecha (A1) o falla Google Calendar (E1) el horario va vacío.
    """
    vacio = {'dia': '', 'hora_inicio': '', 'hora_fin': '', 'activo': True, 'ocupado': False}
    try:
        fecha = buscar_siguiente_fecha(id_calendario, excluir_dias, ahora)
    except (google_calendar.CalendarioNoDisponible, google_calendar.CalendarioSinAcceso):
        return vacio, MENSAJES['error'], 'error'  # E1
    if fecha is None:
        return vacio, MENSAJES['sin_fechas'], 'error'  # A1
    horario = {
        'dia': google_calendar.NOMBRE_DE_DIA[fecha.weekday()],
        'hora_inicio': google_calendar.HORA_INICIO_SUGERIDA.strftime('%H:%M'),
        'hora_fin': google_calendar.HORA_FIN_SUGERIDA.strftime('%H:%M'),
        'activo': True,
        'ocupado': False,
    }
    return horario, MENSAJES['siguiente'] % fecha_con_texto(fecha), 'info'
