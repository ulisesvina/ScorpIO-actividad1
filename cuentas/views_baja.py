"""Vistas del caso de uso Eliminar usuario (baja de la cuenta propia)."""
import logging

from django.contrib.auth import logout
from django.contrib.auth.decorators import login_required
from django.db import DatabaseError
from django.shortcuts import redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.debug import sensitive_post_parameters
from django.views.decorators.http import require_GET, require_http_methods

from cuentas.forms_baja import FormularioEliminarCuenta
from cuentas.servicios import baja

logger = logging.getLogger(__name__)

MENSAJE_CONTRASENA_INCORRECTA = 'Contraseña incorrecta.'
MENSAJE_FALLO_GENERAL = 'Ocurrió un problema al eliminar tu cuenta. Intenta más tarde.'


@sensitive_post_parameters('password')
@never_cache
@login_required
@require_http_methods(['GET', 'POST'])
def eliminar_cuenta(request):
    # Las cuentas de administrador no se eliminan desde aquí (A5).
    if baja.es_administrador(request.user):
        return render(request, 'cuentas/eliminar_cuenta.html', {'bloqueado': True}, status=403)

    if request.method == 'POST':
        form = FormularioEliminarCuenta(request.POST)
        if form.is_valid():
            if not request.user.check_password(form.cleaned_data['password']):
                form.add_error('password', MENSAJE_CONTRASENA_INCORRECTA)
            else:
                eliminada = False
                try:
                    baja.dar_de_baja(request.user)
                    eliminada = True
                except baja.CuentaNoActiva:
                    eliminada = True  # doble envío: la cuenta ya estaba dada de baja
                except DatabaseError:
                    logger.exception('Error de base de datos al eliminar una cuenta')
                    form.add_error(None, MENSAJE_FALLO_GENERAL)
                if eliminada:
                    logout(request)
                    return redirect('cuentas:cuenta_eliminada')
    else:
        form = FormularioEliminarCuenta()
    return render(request, 'cuentas/eliminar_cuenta.html', {'form': form})


@require_GET
def cuenta_eliminada(request):
    return render(request, 'cuentas/cuenta_eliminada.html')
