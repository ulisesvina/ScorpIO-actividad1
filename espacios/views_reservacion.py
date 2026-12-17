"""Vistas de Reservar espacio (ReservacionController)

- reservar_espacio       -> ReservarEspacioIH: el cliente llena fecha, horario y personas
- revisar_y_pagar        -> RevisarYPagarIH: resumen con el total y el botón para pagar
- descartar_reservacion  -> A7: el cliente cancela antes de pagar
- reservacion_confirmada -> ReservacionConfirmadaIH
Los datos del formulario se guardan en la sesión entre la pantalla 1 y la 2.
"""
import logging
from functools import wraps

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import DatabaseError
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from espacios.forms_reservacion import FormularioReservacion
from espacios.models import Reservacion, Tarifa
from espacios.servicios import pago_simulado
from espacios.servicios import reservar_espacio as servicio

logger = logging.getLogger(__name__)

SESION = 'reservar_espacio'


def cliente_requerido(vista):
    """solo un Cliente puede reservar (una Empresa no)"""

    @login_required
    @wraps(vista)
    def envoltura(request, *args, **kwargs):
        if request.user.es_empresa:
            raise PermissionDenied('Solo los clientes pueden reservar espacios')
        return vista(request, *args, **kwargs)

    return envoltura


def _no_disponible(request):
    """A8: el espacio ya no está publicado, se regresa al catálogo con su aviso"""
    request.session.pop(SESION, None)
    return redirect(reverse('espacios:buscar_espacios') + '?aviso=no_disponible')


def _datos_guardados(request, id_espacio):
    """lo que el cliente llenó en la pantalla 1 (o None si es de otro espacio)"""
    guardado = request.session.get(SESION)
    if guardado and guardado['id_espacio'] == id_espacio:
        return guardado['formulario']
    return None


def _reservaciones_del_dia(espacio, fecha):
    """A4: horarios ya reservados ese día, para mostrarlos en gris"""
    if not fecha:
        return []
    return Reservacion.objects.filter(
        espacio=espacio, estado__in=Reservacion.ESTADOS_VIGENTES, inicio__date=fecha,
    ).order_by('inicio')


@cliente_requerido
def reservar_espacio(request, id_espacio):
    """pasos 1 a 4: formulario de la reservación"""
    try:
        espacio = servicio.obtener_espacio(id_espacio)
    except servicio.EspacioNoDisponible:
        return _no_disponible(request)

    aviso = None
    if request.method == 'POST':
        form = FormularioReservacion(espacio, request.POST)
        if form.is_valid():
            try:
                servicio.revisar(id_espacio, form.datos())
            except servicio.EspacioNoDisponible:  # A8
                return _no_disponible(request)
            except servicio.DatosInvalidos as error:  # A1, A2, A3 y por semana
                form.poner_errores(error.errores)
            except servicio.HorarioNoDisponible as error:  # A4 y A5
                aviso = str(error)
            except servicio.ErrorCalendario:  # E2
                aviso = servicio.MENSAJES['error_calendario']
            except DatabaseError:  # E1
                logger.exception('Error de base de datos al revisar la reservación del espacio %s', id_espacio)
                aviso = servicio.MENSAJES['error']
            else:
                # todo bien: se guardan los datos y se pasa a "Revisar y pagar"
                datos = request.POST.dict()
                datos.pop('csrfmiddlewaretoken', None)
                request.session[SESION] = {'id_espacio': id_espacio, 'formulario': datos}
                return redirect('espacios:revisar_y_pagar', id_espacio=id_espacio)
    else:
        # si regresa de "Revisar y pagar" se vuelven a poner sus datos
        form = FormularioReservacion(espacio, initial=_datos_guardados(request, id_espacio))

    fecha = form.cleaned_data.get('fecha') if form.is_bound and form.is_valid() else None
    return render(request, 'espacios/reservar_espacio.html', {
        'espacio': espacio,
        'form': form,
        'aviso': aviso,
        'horarios': espacio.horarios.filter(disponible=True),
        'ocupadas': _reservaciones_del_dia(espacio, fecha),
        'fecha': fecha,
        'por_semana': espacio.tarifa.periodo == Tarifa.POR_SEMANA,
        'mensaje_semana': servicio.MENSAJES['por_semana'],
    })


@cliente_requerido
def revisar_y_pagar(request, id_espacio):
    """pasos 5 y 6: resumen y pago"""
    guardado = _datos_guardados(request, id_espacio)
    if guardado is None:
        return redirect('espacios:reservar_espacio', id_espacio=id_espacio)
    try:
        espacio = servicio.obtener_espacio(id_espacio)
    except servicio.EspacioNoDisponible:
        return _no_disponible(request)
    form = FormularioReservacion(espacio, guardado)
    form.is_valid()
    datos = form.datos()

    try:
        if request.method == 'POST':
            reservacion, correo_enviado = servicio.crear_reservacion(id_espacio, datos, request.user)
            request.session.pop(SESION, None)
            if correo_enviado:
                messages.success(request, servicio.MENSAJES['confirmada'])
            else:  # E3: la reservación sí quedó, solo falló el correo
                messages.success(request, servicio.MENSAJES['sin_correo'])
            return redirect('espacios:reservacion_confirmada', id_reservacion=reservacion.pk)
        espacio, inicio, fin, total = servicio.revisar(id_espacio, datos)
    except servicio.EspacioNoDisponible:  # A8
        return _no_disponible(request)
    except servicio.DatosInvalidos as error:
        mensaje = list(error.errores.values())[0]
    except servicio.HorarioNoDisponible as error:  # A4, A5 y A6
        mensaje = str(error)
    except servicio.ErrorCalendario:  # E2
        mensaje = servicio.MENSAJES['error_calendario']
    except (DatabaseError, pago_simulado.PagoRechazado):  # E1
        logger.exception('No se pudo hacer la reservación del espacio %s', id_espacio)
        mensaje = servicio.MENSAJES['error']
    else:
        return render(request, 'espacios/revisar_y_pagar.html', {
            'espacio': espacio, 'inicio': inicio, 'fin': fin, 'total': total,
            'cantidad_personas': datos['cantidad_personas'],
        })
    # si algo falló se regresa al formulario (con sus datos) y se muestra el mensaje
    messages.error(request, mensaje)
    return redirect('espacios:reservar_espacio', id_espacio=id_espacio)


@require_POST
@cliente_requerido
def descartar_reservacion(request, id_espacio):
    """A7: el cliente cancela, no se guarda nada"""
    request.session.pop(SESION, None)
    return redirect('espacios:detalle_espacio', id_espacio=id_espacio)


@cliente_requerido
def reservacion_confirmada(request, id_reservacion):
    """paso 7: resumen de la reservación (solo la ve el cliente que la hizo)"""
    reservacion = get_object_or_404(Reservacion, pk=id_reservacion, cliente=request.user)
    return render(request, 'espacios/reservacion_confirmada.html', {'reservacion': reservacion})
