"""BajaService: baja lógica de cuentas (caso de uso Eliminar usuario).

«Dar de baja» no borra filas: deja la cuenta con el correo ya verificado y
`is_active=False`. Así se conserva el historial (espacios y reservas futuras) y
el correo queda reservado. Reactivar una cuenta es trabajo del administrador.
"""
from django.db import transaction

from cuentas.models import EnlaceVerificacion, Usuario

MENSAJE_ADMIN_PROPIA = 'No puedes dar de baja tu propia cuenta de administrador.'
MENSAJE_SOLO_SUPERUSUARIO = 'Solo un superusuario puede dar de baja cuentas de administrador.'


class BajaNoPermitida(Exception):
    """El actor no puede dar de baja esa cuenta."""


class CuentaNoActiva(Exception):
    """La cuenta ya estaba dada de baja o nunca se activó (pendiente de verificación)."""


def es_administrador(usuario):
    return usuario.is_staff or usuario.is_superuser


def _anular_enlaces_pendientes(usuario):
    EnlaceVerificacion.objects.filter(usuario=usuario, usado_en__isnull=True).delete()


def dar_de_baja(usuario):
    """Da de baja una cuenta activa. Todo o nada: si algo falla no se cambia nada."""
    with transaction.atomic():
        cuenta = Usuario.objects.select_for_update().get(pk=usuario.pk)
        if not cuenta.is_active:
            raise CuentaNoActiva()
        cuenta.is_active = False
        cuenta.save(update_fields=['is_active'])
        _anular_enlaces_pendientes(cuenta)
    return cuenta


def dar_de_baja_por(actor, objetivo):
    """Baja hecha por un administrador sobre otra cuenta (valida permisos)."""
    if objetivo.pk == actor.pk and es_administrador(actor):
        raise BajaNoPermitida(MENSAJE_ADMIN_PROPIA)
    if es_administrador(objetivo) and not actor.is_superuser:
        raise BajaNoPermitida(MENSAJE_SOLO_SUPERUSUARIO)
    return dar_de_baja(objetivo)
