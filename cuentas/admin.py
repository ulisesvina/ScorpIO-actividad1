from django.contrib import admin, messages

from .models import Empresa, Usuario
from .servicios import baja


@admin.action(description='Dar de baja a los usuarios seleccionados', permissions=['change'])
def dar_de_baja_usuarios(modeladmin, request, queryset):
    """Baja lógica (no borra datos). No aplica a la propia cuenta ni a cuentas no activas."""
    dadas = 0
    for usuario in queryset:
        try:
            baja.dar_de_baja_por(request.user, usuario)
            dadas += 1
        except baja.BajaNoPermitida as error:
            modeladmin.message_user(request, '%s: %s' % (usuario.correo, error), messages.WARNING)
        except baja.CuentaNoActiva:
            modeladmin.message_user(
                request, '%s: la cuenta no está activa (ya dada de baja o pendiente de verificación).' % usuario.correo,
                messages.WARNING,
            )
    modeladmin.message_user(request, '%d cuenta(s) dada(s) de baja.' % dadas, messages.SUCCESS)


@admin.register(Usuario)
class UsuarioAdmin(admin.ModelAdmin):
    """Consulta y baja de cuentas. No permite crear usuarios desde aquí (la contraseña
    se guardaría sin hash; para el primer administrador usa `createsuperuser`) ni
    borrarlos (se dan de baja). Para reactivar una cuenta dada de baja, marca «activa»."""

    list_display = ('correo', 'nombre', 'es_empresa', 'estado_cuenta', 'is_active', 'correo_verificado_en', 'fecha_registro')
    list_filter = ('es_empresa', 'is_active')
    search_fields = ('correo', 'nombre')
    readonly_fields = ('password', 'last_login', 'fecha_registro')
    actions = [dar_de_baja_usuarios]

    @admin.display(description='estado')
    def estado_cuenta(self, obj):
        return obj.estado

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Empresa)
class EmpresaAdmin(admin.ModelAdmin):
    list_display = ('usuario', 'rfc')
    search_fields = ('rfc', 'usuario__correo')
