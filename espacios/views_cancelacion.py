"""Vistas de Cancelar reserva (CancelarReservaController)

- mis_reservaciones      -> lista (Cliente: las suyas; Empresa: las de sus espacios)
- detalle_reservacion    -> detalle con politicas y boton "Cancelar reserva" (paso 2)
- cancelar_reservacion   -> pasos 3 y 4: revisa y abre el pop-up de confirmacion
- confirmar_cancelacion  -> pasos 5 a 10
Los pop-ups de mensajes usan django.contrib.messages
"""
import logging

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import DatabaseError
from django.http import Http404
from django.shortcuts import redirect, render
from django.utils import timezone
from django.views.decorators.http import require_GET, require_POST

from espacios.servicios import cancelar_reservacion as servicio

logger = logging.getLogger(__name__)


def _buscar(request, id_reservacion):
    try:
        return servicio.obtener_reservacion(id_reservacion, request.user)
    except servicio.ReservacionNoEncontrada:
        raise Http404('La reservación no existe.')


def _pantalla_detalle(request, reservacion, **extra):
    return render(request, 'espacios/detalle_reservacion.html', {
        'reservacion': reservacion,
        'cancelable': servicio.es_cancelable(reservacion),
        'es_empresa': request.user.es_empresa,
        'politicas': servicio.POLITICAS,
        **extra,
    })


def _avisar_y_volver(request, mensaje, id_reservacion):
    messages.error(request, mensaje)
    return redirect('espacios:detalle_reservacion', id_reservacion=id_reservacion)


@login_required
@require_GET
def mis_reservaciones(request):
    ahora = timezone.now()
    reservaciones = servicio.reservaciones_de(request.user).order_by('-inicio')
    filas = [(reservacion, servicio.es_cancelable(reservacion, ahora)) for reservacion in reservaciones]
    return render(request, 'espacios/mis_reservaciones.html', {
        'filas': filas,
        'es_empresa': request.user.es_empresa,
    })


@login_required
@require_GET
def detalle_reservacion(request, id_reservacion):
    return _pantalla_detalle(request, _buscar(request, id_reservacion))


@login_required
@require_GET
def cancelar_reservacion(request, id_reservacion):
    """paso 4: revisa que siga activa y muestra el pop-up con el reembolso"""
    reservacion = _buscar(request, id_reservacion)
    try:
        servicio.validar_cancelable(reservacion)
    except servicio.ReservacionYaCancelada:  # A3
        return _avisar_y_volver(request, servicio.MENSAJES['ya_cancelada'], id_reservacion)
    except servicio.ReservacionYaIniciada:  # A2
        return _avisar_y_volver(request, servicio.MENSAJES['ya_inicio'], id_reservacion)
    reembolso = servicio.calcular_reembolso(reservacion)
    return _pantalla_detalle(
        request, reservacion, confirmar=True,
        mensaje_confirmacion=servicio.mensaje_confirmacion(reservacion),
        detalle_reembolso=servicio.detalle_reembolso(reembolso),
    )


@require_POST
@login_required
def confirmar_cancelacion(request, id_reservacion):
    """pasos 5 a 10"""
    try:
        resultado = servicio.cancelar_reservacion(id_reservacion, request.user)
    except servicio.ReservacionNoEncontrada:
        raise Http404('La reservación no existe.')
    except servicio.ReservacionYaCancelada:  # A3
        return _avisar_y_volver(request, servicio.MENSAJES['ya_cancelada'], id_reservacion)
    except servicio.ReservacionYaIniciada:  # A2
        return _avisar_y_volver(request, servicio.MENSAJES['ya_inicio'], id_reservacion)
    except DatabaseError:  # E1
        logger.exception('Error de base de datos al cancelar la reservación %s', id_reservacion)
        return _avisar_y_volver(request, servicio.MENSAJES['error'], id_reservacion)

    if resultado.calendario_actualizado and resultado.correo_enviado:
        messages.success(request, servicio.MENSAJES['cancelada'])
    else:
        if not resultado.calendario_actualizado:  # E2
            messages.warning(request, servicio.MENSAJES['error_calendario'])
        if not resultado.correo_enviado:  # E3
            messages.warning(request, servicio.MENSAJES['error_correo'])
    return redirect('espacios:mis_reservaciones')