"""EliminarEspacioService del caso de uso Eliminar espacio

Como en el diagrama de clases:
- validarPermiso()                -> validar_permiso()
- revisarReservacionesVigentes()  -> revisar_reservaciones_vigentes()
- desactivarEspacio()             -> desactivar_espacio()
EspacioRepository, ReservacionRepository y ConexionBD -> ORM de Django
"""
from django.db import transaction

from espacios.models import Espacio

MENSAJES = {
    'confirmar': '¿Seguro que quieres eliminar el espacio «%s»? Los clientes ya no podrán verlo ni reservarlo',
    'eliminado': 'El espacio se eliminó correctamente',
    'con_reservaciones': (
        'No se puede eliminar el espacio porque tiene reservaciones pendientes (%s). '
        'Podrás eliminarlo cuando terminen o se cancelen'
    ),
    'no_disponible': 'El espacio que buscas ya no está disponible',
    'error': 'No se pudo eliminar el espacio. Inténtalo más tarde',
}


class EspacioNoDisponible(Exception):
    """A3: el espacio ya se eliminó o no es de la Empresa"""


class TieneReservacionesVigentes(Exception):
    """A2: el espacio tiene reservaciones que todavía no pasan"""

    def __init__(self, reservaciones):
        fechas = ', '.join(str(reservacion) for reservacion in reservaciones)
        super().__init__(MENSAJES['con_reservaciones'] % fechas)


def es_administrador(usuario):
    # acordamos que el Administrador es un usuario con is_staff
    return usuario.is_staff


def validar_permiso(id_espacio, usuario):
    """regresa el espacio si sigue publicado y el usuario lo puede eliminar (A3)"""
    espacio = Espacio.objects.filter(pk=id_espacio).first()  # buscarPorId
    if espacio is None or not espacio.esta_disponible():
        raise EspacioNoDisponible()

    # la Empresa solo puede eliminar sus espacios, el Administrador cualquiera
    if not es_administrador(usuario):
        empresa = getattr(usuario, 'empresa', None)
        if not espacio.pertenece_a(empresa):
            raise EspacioNoDisponible()
    return espacio


def revisar_reservaciones_vigentes(espacio):
    """si hay reservaciones que todavía no pasan, no se puede eliminar (A2)"""
    vigentes = []
    for reservacion in espacio.reservaciones.all():  # buscarPorEspacio
        if reservacion.es_vigente():
            vigentes.append(reservacion)
    if vigentes:
        raise TieneReservacionesVigentes(vigentes)


def desactivar_espacio(id_espacio, usuario):
    """paso 6: vuelve a revisar todo y deja el espacio inactivo

    va dentro de una transacción para que si falla la base de datos (E1)
    no quede nada a medias y el espacio siga publicado
    """
    with transaction.atomic():
        espacio = validar_permiso(id_espacio, usuario)
        revisar_reservaciones_vigentes(espacio)  # se revisa otra vez (A2)
        espacio.desactivar()
        espacio.save(update_fields=['estado'])  # actualizarEspacio
    return espacio
