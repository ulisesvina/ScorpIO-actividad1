from unittest import mock

from django.contrib.auth import SESSION_KEY
from django.core import mail
from django.db import DatabaseError
from django.test import Client, RequestFactory, TestCase
from django.urls import reverse
from django.utils import timezone

from cuentas.models import Empresa, EnlaceVerificacion, Usuario
from cuentas.servicios import baja, registro
from cuentas.servicios.verificacion import generar_enlace

CLAVE = 'Reserva2026-Hub'
ELIMINAR = reverse('cuentas:eliminar_cuenta')
ELIMINADA = reverse('cuentas:cuenta_eliminada')
INICIO = reverse('cuentas:inicio')
LOGIN = reverse('cuentas:iniciar_sesion')


def crear_activo(correo='ana@ejemplo.com', es_empresa=False, nombre='Ana Pérez'):
    usuario = Usuario.objects.create_user(
        correo, CLAVE, nombre=nombre, es_empresa=es_empresa,
        is_active=True, correo_verificado_en=timezone.now(),
    )
    if es_empresa:
        Empresa.objects.create(usuario=usuario, rfc='CSO010203AB1')
    return usuario


def crear_dada_de_baja(correo='baja@ejemplo.com'):
    usuario = crear_activo(correo)
    baja.dar_de_baja(usuario)
    usuario.refresh_from_db()
    return usuario


class FlujoNormalTests(TestCase):
    def setUp(self):
        self.usuario = crear_activo()
        self.client.force_login(self.usuario)

    def test_pantalla_de_confirmacion(self):
        respuesta = self.client.get(ELIMINAR)
        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, 'Eliminar mi cuenta')
        self.assertContains(respuesta, 'no se puede deshacer')
        self.usuario.refresh_from_db()
        self.assertTrue(self.usuario.is_active)  # abrir la pantalla no elimina nada

    def test_el_inicio_ofrece_eliminar_la_cuenta(self):
        self.assertContains(self.client.get(INICIO), 'Eliminar mi cuenta')

    def test_baja_correcta(self):
        respuesta = self.client.post(ELIMINAR, {'password': CLAVE})
        self.assertRedirects(respuesta, ELIMINADA)
        self.usuario.refresh_from_db()
        self.assertFalse(self.usuario.is_active)
        self.assertIsNotNone(self.usuario.correo_verificado_en)
        self.assertEqual(self.usuario.estado, 'Dada de baja')
        self.assertEqual(Usuario.objects.count(), 1)  # no se borra la fila

    def test_la_baja_cierra_la_sesion(self):
        self.client.post(ELIMINAR, {'password': CLAVE})
        self.assertNotIn(SESSION_KEY, self.client.session)
        self.assertRedirects(self.client.get(INICIO), LOGIN + '?next=' + INICIO, fetch_redirect_response=False)

    def test_pantalla_cuenta_eliminada(self):
        respuesta = self.client.post(ELIMINAR, {'password': CLAVE}, follow=True)
        self.assertContains(respuesta, 'Tu cuenta fue eliminada')

    def test_no_se_puede_volver_a_iniciar_sesion(self):
        self.client.post(ELIMINAR, {'password': CLAVE})
        respuesta = self.client.post(LOGIN, {'correo': 'ana@ejemplo.com', 'password': CLAVE})
        self.assertContains(respuesta, 'Correo o contraseña incorrectos.')
        self.assertNotIn(SESSION_KEY, self.client.session)

    def test_los_datos_de_empresa_se_conservan(self):
        empresa = crear_activo('empresa@ejemplo.com', es_empresa=True, nombre='Clínica')
        self.client.force_login(empresa)
        self.client.post(ELIMINAR, {'password': CLAVE})
        self.assertEqual(Empresa.objects.get(usuario=empresa).rfc, 'CSO010203AB1')

    def test_las_otras_sesiones_de_la_cuenta_dejan_de_valer(self):
        otro_navegador = Client()
        otro_navegador.force_login(self.usuario)
        self.assertEqual(otro_navegador.get(INICIO).status_code, 200)
        self.client.post(ELIMINAR, {'password': CLAVE})
        self.assertRedirects(otro_navegador.get(INICIO), LOGIN + '?next=' + INICIO, fetch_redirect_response=False)

    def test_se_anulan_los_enlaces_pendientes(self):
        generar_enlace(self.usuario)
        self.assertEqual(EnlaceVerificacion.objects.filter(usuario=self.usuario).count(), 1)
        self.client.post(ELIMINAR, {'password': CLAVE})
        self.assertEqual(EnlaceVerificacion.objects.filter(usuario=self.usuario).count(), 0)


class FlujosAlternativosTests(TestCase):
    def setUp(self):
        self.usuario = crear_activo()
        self.client.force_login(self.usuario)

    def assertSigueActiva(self):
        self.usuario.refresh_from_db()
        self.assertTrue(self.usuario.is_active)
        self.assertEqual(self.client.session[SESSION_KEY], str(self.usuario.pk))

    def test_a1_contrasena_vacia(self):
        respuesta = self.client.post(ELIMINAR, {'password': ''})
        self.assertContains(respuesta, 'Ingresa tu contraseña para confirmar.')
        self.assertSigueActiva()

    def test_a2_contrasena_incorrecta(self):
        respuesta = self.client.post(ELIMINAR, {'password': 'Otra-Clave-2026'})
        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, 'Contraseña incorrecta.')
        self.assertNotContains(respuesta, 'Otra-Clave-2026')
        self.assertSigueActiva()

    def test_a3_cancelar_regresa_al_inicio(self):
        respuesta = self.client.get(ELIMINAR)
        self.assertContains(respuesta, 'href="%s"' % INICIO)
        self.assertContains(respuesta, 'Cancelar')
        self.assertSigueActiva()

    def test_a4_sin_sesion_se_pide_iniciar_sesion(self):
        anonimo = Client()
        self.assertRedirects(anonimo.get(ELIMINAR), LOGIN + '?next=' + ELIMINAR, fetch_redirect_response=False)
        anonimo.post(ELIMINAR, {'password': CLAVE})
        self.usuario.refresh_from_db()
        self.assertTrue(self.usuario.is_active)

    def test_a5_el_administrador_no_puede_eliminarse_desde_aqui(self):
        admin = Usuario.objects.create_superuser('admin@ejemplo.com', CLAVE, nombre='Admin')
        self.client.force_login(admin)
        respuesta = self.client.get(ELIMINAR)
        self.assertEqual(respuesta.status_code, 403)
        self.assertContains(respuesta, 'no se pueden eliminar desde aquí', status_code=403)
        self.client.post(ELIMINAR, {'password': CLAVE})
        admin.refresh_from_db()
        self.assertTrue(admin.is_active)

    def test_a5_el_inicio_del_administrador_no_ofrece_eliminar(self):
        admin = Usuario.objects.create_superuser('admin@ejemplo.com', CLAVE, nombre='Admin')
        self.client.force_login(admin)
        self.assertNotContains(self.client.get(INICIO), 'Eliminar mi cuenta')

    def test_la_baja_solo_ocurre_por_post(self):
        self.client.get(ELIMINAR)
        self.assertEqual(self.client.delete(ELIMINAR).status_code, 405)
        self.assertSigueActiva()


class FlujoExcepcionalTests(TestCase):
    def test_e1_fallo_de_base_de_datos_no_elimina_nada(self):
        usuario = crear_activo()
        self.client.force_login(usuario)
        with mock.patch('cuentas.servicios.baja._anular_enlaces_pendientes', side_effect=DatabaseError('caída')):
            respuesta = self.client.post(ELIMINAR, {'password': CLAVE})
        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, 'Intenta más tarde')
        usuario.refresh_from_db()
        self.assertTrue(usuario.is_active)  # la transacción se revirtió
        self.assertEqual(self.client.session[SESSION_KEY], str(usuario.pk))


class ServicioDeBajaTests(TestCase):
    def test_no_se_puede_dar_de_baja_dos_veces(self):
        usuario = crear_dada_de_baja()
        with self.assertRaises(baja.CuentaNoActiva):
            baja.dar_de_baja(usuario)

    def test_una_cuenta_pendiente_no_se_da_de_baja(self):
        pendiente = Usuario.objects.create_user('p@ejemplo.com', CLAVE, nombre='Pendiente')
        with self.assertRaises(baja.CuentaNoActiva):
            baja.dar_de_baja(pendiente)
        self.assertEqual(pendiente.estado, 'Pendiente de verificación')

    def test_un_administrador_no_se_da_de_baja_a_si_mismo(self):
        admin = Usuario.objects.create_superuser('admin@ejemplo.com', CLAVE, nombre='Admin')
        with self.assertRaises(baja.BajaNoPermitida):
            baja.dar_de_baja_por(admin, admin)
        admin.refresh_from_db()
        self.assertTrue(admin.is_active)

    def test_solo_un_superusuario_da_de_baja_a_otro_administrador(self):
        superusuario = Usuario.objects.create_superuser('admin@ejemplo.com', CLAVE, nombre='Admin')
        personal = Usuario.objects.create_user(
            'staff@ejemplo.com', CLAVE, nombre='Staff', is_staff=True,
            is_active=True, correo_verificado_en=timezone.now(),
        )
        with self.assertRaises(baja.BajaNoPermitida):
            baja.dar_de_baja_por(personal, superusuario)
        baja.dar_de_baja_por(superusuario, personal)
        personal.refresh_from_db()
        self.assertFalse(personal.is_active)


class AccionDelPanelTests(TestCase):
    changelist = reverse('admin:cuentas_usuario_changelist')

    def setUp(self):
        self.admin = Usuario.objects.create_superuser('admin@ejemplo.com', CLAVE, nombre='Admin')
        self.client.force_login(self.admin)

    def aplicar(self, *usuarios):
        return self.client.post(self.changelist, {
            'action': 'dar_de_baja_usuarios',
            'index': 0,
            '_selected_action': [u.pk for u in usuarios],
        }, follow=True)

    def test_el_panel_ofrece_la_baja_y_no_el_borrado(self):
        respuesta = self.client.get(self.changelist)
        self.assertContains(respuesta, 'dar_de_baja_usuarios')
        self.assertNotContains(respuesta, 'delete_selected')

    def test_da_de_baja_a_los_seleccionados(self):
        ana, luis = crear_activo('ana@ejemplo.com'), crear_activo('luis@ejemplo.com', nombre='Luis')
        respuesta = self.aplicar(ana, luis)
        self.assertContains(respuesta, '2 cuenta(s) dada(s) de baja.')
        for u in (ana, luis):
            u.refresh_from_db()
            self.assertFalse(u.is_active)
            self.assertEqual(u.estado, 'Dada de baja')
        self.assertEqual(Usuario.objects.count(), 3)

    def test_no_incluye_la_propia_cuenta(self):
        ana = crear_activo()
        respuesta = self.aplicar(self.admin, ana)
        self.assertContains(respuesta, 'No puedes dar de baja tu propia cuenta de administrador.')
        self.admin.refresh_from_db()
        ana.refresh_from_db()
        self.assertTrue(self.admin.is_active)
        self.assertFalse(ana.is_active)

    def test_una_cuenta_pendiente_se_omite(self):
        pendiente = Usuario.objects.create_user('p@ejemplo.com', CLAVE, nombre='Pendiente')
        respuesta = self.aplicar(pendiente)
        self.assertContains(respuesta, 'la cuenta no está activa')
        self.assertContains(respuesta, '0 cuenta(s) dada(s) de baja.')
        pendiente.refresh_from_db()
        self.assertEqual(pendiente.estado, 'Pendiente de verificación')


class AjustesEnOtrosCasosDeUsoTests(TestCase):
    """Una cuenta dada de baja no se puede reactivar por el registro ni por enlaces."""

    def datos_de_registro(self, correo):
        return {'tipo_cuenta': 'cliente', 'nombre': 'Otra Persona', 'correo': correo,
                'password1': 'Otra-Clave-2026', 'password2': 'Otra-Clave-2026', 'rfc': ''}

    def test_el_correo_de_una_cuenta_dada_de_baja_no_se_registra_de_nuevo(self):
        usuario = crear_dada_de_baja()
        respuesta = self.client.post(reverse('cuentas:registro'), self.datos_de_registro(usuario.correo))
        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, 'cuenta dada de baja')
        usuario.refresh_from_db()
        self.assertFalse(usuario.is_active)
        self.assertTrue(usuario.check_password(CLAVE))  # no se reescribió la contraseña
        self.assertEqual(Usuario.objects.count(), 1)
        self.assertEqual(len(mail.outbox), 0)

    def test_el_servicio_de_registro_tambien_lo_rechaza(self):
        usuario = crear_dada_de_baja()
        datos = {'nombre': 'X', 'correo': usuario.correo, 'password': 'Otra-Clave-2026',
                 'es_empresa': False, 'rfc': ''}
        with self.assertRaises(registro.CorreoDeCuentaDadaDeBaja):
            registro.registrar(datos, RequestFactory().get('/'))
        usuario.refresh_from_db()
        self.assertFalse(usuario.is_active)

    def test_el_reenvio_de_correo_no_aplica_a_cuentas_dadas_de_baja(self):
        usuario = crear_dada_de_baja()
        self.client.post(reverse('cuentas:reenviar_correo'), {'correo': usuario.correo})
        self.assertEqual(len(mail.outbox), 0)
        usuario.refresh_from_db()
        self.assertFalse(usuario.is_active)

    def test_un_enlace_de_verificacion_no_reactiva_una_cuenta_dada_de_baja(self):
        usuario = crear_dada_de_baja()
        _enlace, token = generar_enlace(usuario)
        respuesta = self.client.get(reverse('cuentas:verificar', args=[token]))
        self.assertEqual(respuesta.status_code, 404)
        usuario.refresh_from_db()
        self.assertFalse(usuario.is_active)
