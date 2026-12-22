from datetime import timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from espacios.models import Espacio, Reservacion
from espacios.tests.test_modelos import DATOS_GENERALES, crear_empresa
from cuentas.models import Empresa, Usuario


class HistorialEspacioTests(TestCase):
    def setUp(self):
        self.empresa = crear_empresa()
        self.espacio = Espacio.objects.create(
            empresa=self.empresa, estado=Espacio.PUBLICADO, **DATOS_GENERALES,
        )
        self.url = reverse('espacios:historial_espacio', args=[self.espacio.pk])

    def test_empresa_ve_historial_completo_en_orden_cronologico_inverso(self):
        ahora = timezone.now()
        antiguas = Reservacion.objects.create(
            espacio=self.espacio, inicio=ahora, fin=ahora + timedelta(hours=1),
            cantidad_personas=3, estado=Reservacion.CANCELADA,
        )
        recientes = Reservacion.objects.create(
            espacio=self.espacio, inicio=ahora + timedelta(days=1),
            fin=ahora + timedelta(days=1, hours=1), cantidad_personas=5,
            estado=Reservacion.CONFIRMADA,
        )
        self.client.force_login(self.empresa.usuario)

        respuesta = self.client.get(self.url)

        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(list(respuesta.context['reservaciones']), [recientes, antiguas])
        self.assertContains(respuesta, 'Cancelada')
        self.assertContains(respuesta, 'Confirmada')

    def test_historial_vacio_muestra_mensaje(self):
        self.client.force_login(self.empresa.usuario)
        respuesta = self.client.get(self.url)
        self.assertContains(respuesta, 'Este espacio todavía no tiene reservaciones.')

    def test_no_permite_ver_espacio_de_otra_empresa(self):
        usuario = Usuario.objects.create_user(
            correo='otra@example.com', password='Prueba123!', nombre='Otra empresa',
            es_empresa=True, is_active=True,
        )
        otra = Empresa.objects.create(usuario=usuario, rfc='OTR123456ABC')
        self.client.force_login(otra.usuario)
        self.assertEqual(self.client.get(self.url).status_code, 404)

    def test_cliente_no_puede_consultar_historial(self):
        cliente = Usuario.objects.create_user(
            correo='cliente@example.com', password='Prueba123!', nombre='Cliente', is_active=True,
        )
        self.client.force_login(cliente)
        self.assertEqual(self.client.get(self.url).status_code, 403)

    def test_requiere_inicio_de_sesion(self):
        respuesta = self.client.get(self.url)
        self.assertEqual(respuesta.status_code, 302)
        self.assertIn('/cuentas/iniciar-sesion/', respuesta.url)

    def test_vista_responde_correctamente(self):
        # Verifica el renderizado HTTP sin acceder al contexto de plantilla de Django.
        self.client.force_login(self.empresa.usuario)
        respuesta = self.client.get(self.url)
        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, 'Historial de reservaciones')
