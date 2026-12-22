"""La pantalla de Inicio lleva a las páginas de Publicar espacio."""
from django.test import TestCase
from django.urls import reverse

from cuentas.models import Usuario
from espacios.tests.test_vistas import crear_empresa


class AccesosDeInicioTests(TestCase):
    def test_empresa_ve_los_enlaces_a_sus_espacios(self):
        empresa = crear_empresa()
        self.client.force_login(empresa.usuario)
        respuesta = self.client.get(reverse('cuentas:inicio'))
        self.assertContains(respuesta, 'href="%s"' % reverse('espacios:mis_espacios'))
        self.assertContains(respuesta, 'href="%s"' % reverse('espacios:formulario_espacio'))

    def test_cliente_no_ve_esos_enlaces(self):
        cliente = Usuario.objects.create_user(
            correo='ana@ejemplo.com', password='Reserva2026-Hub', nombre='Ana', is_active=True,
        )
        self.client.force_login(cliente)
        respuesta = self.client.get(reverse('cuentas:inicio'))
        self.assertNotContains(respuesta, reverse('espacios:formulario_espacio'))
