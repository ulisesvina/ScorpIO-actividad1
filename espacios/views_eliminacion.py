"""Vistas de Eliminar espacio (EspacioController)

- eliminar_espacio      -> eliminarEspacio(): revisa el espacio y abre ConfirmarEliminacionIH
- confirmar_eliminacion -> confirmarEliminacion(): deja el espacio inactivo
- espacios_plataforma   -> ListaEspaciosPlataformaIH (solo el Administrador)
Los pop-ups de MensajeIH se muestran con los mensajes de Django (django.contrib.messages)
"""
import logging
from functools import wraps

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import DatabaseError
from django.shortcuts import redirect, render
from django.views.decorators.http import require_GET, require_POST

from espacios.models import Espacio
from espacios.servicios import eliminar_espacio as servicio

logger = logging.getLogger(__name__)


def empresa_o_administrador(vista):
    """solo una Empresa o el Administrador pueden eliminar espacios"""

    @login_required
    @wraps(vista)
    def envoltura(request, *args, **kwargs):
        if not (request.user.es_empresa or servicio.es_administrador(request.user)):
            raise PermissionDenied('No tienes permiso para eliminar espacios')
        return vista(request, *args, **kwargs)

    return envoltura


def _lista(usuario):
    """a qué lista se regresa: la Empresa a "Mis espacios", el Administrador a la de la plataforma"""
    if usuario.es_empresa:
        return 'espacios:mis_espacios'
    return 'espacios:espacios_plataforma'


def _regresar_con_error(request, mensaje):
    messages.error(request, mensaje)
    return redirect(_lista(request.user))


@require_GET
@empresa_o_administrador
def eliminar_espacio(request, id_espacio):
    """pasos 3 y 4: revisa el espacio y muestra el pop-up para confirmar"""
    try:
        espacio = servicio.validar_permiso(id_espacio, request.user)
        servicio.revisar_reservaciones_vigentes(espacio)
    except servicio.EspacioNoDisponible:  # A3
        return _regresar_con_error(request, servicio.MENSAJES['no_disponible'])
    except servicio.TieneReservacionesVigentes as error:  # A2
        return _regresar_con_error(request, str(error))
    except DatabaseError:  # E1
        logger.exception('Error de base de datos al revisar el espacio %s', id_espacio)
        return _regresar_con_error(request, servicio.MENSAJES['error'])

    # se vuelve a mostrar la lista, ahora con el pop-up de confirmación abierto
    if request.user.es_empresa:
        espacios = request.user.empresa.espacios.filter(estado=Espacio.PUBLICADO).order_by('-id')
        plantilla = 'espacios/mis_espacios.html'
    else:
        espacios = Espacio.objects.filter(estado=Espacio.PUBLICADO).order_by('-id')
        plantilla = 'espacios/espacios_plataforma.html'
    return render(request, plantilla, {
        'espacios': espacios,
        'confirmar': espacio,
        'mensaje_confirmacion': servicio.MENSAJES['confirmar'] % espacio.nombre,
    })


@require_POST
@empresa_o_administrador
def confirmar_eliminacion(request, id_espacio):
    """pasos 5 y 6: deja el espacio inactivo y actualiza la lista"""
    try:
        servicio.desactivar_espacio(id_espacio, request.user)
    except servicio.EspacioNoDisponible:  # A3
        return _regresar_con_error(request, servicio.MENSAJES['no_disponible'])
    except servicio.TieneReservacionesVigentes as error:  # A2
        return _regresar_con_error(request, str(error))
    except DatabaseError:  # E1
        logger.exception('Error de base de datos al eliminar el espacio %s', id_espacio)
        return _regresar_con_error(request, servicio.MENSAJES['error'])

    messages.success(request, servicio.MENSAJES['eliminado'])
    return redirect(_lista(request.user))


@require_GET
@login_required
def espacios_plataforma(request):
    """lista de todos los espacios publicados, solo para el Administrador"""
    if not servicio.es_administrador(request.user):
        raise PermissionDenied('Solo el Administrador puede ver esta lista')
    espacios = Espacio.objects.filter(estado=Espacio.PUBLICADO).select_related('empresa__usuario').order_by('-id')
    return render(request, 'espacios/espacios_plataforma.html', {'espacios': espacios})
