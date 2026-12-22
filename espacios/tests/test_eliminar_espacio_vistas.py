"""Pruebas de las pantallas de Eliminar espacio"""
from unittest import mock

from django.db import DatabaseError
from django.test import TestCase
from django.urls import reverse

from cuentas.models import Empresa, Usuario
from espacios.models import Espacio
from espacios.servicios import eliminar_espacio as servicio
from espacios.tests.test_eliminar_espacio_servicio import crear_espacio, crear_reservacion
from espacios.tests.test_modelos import crear_empresa


class EliminarEspacioVistasTests(TestCase):
    def setUp(self):
        self.empresa = crear_empresa()
        self.espacio = crear_espacio(self.empresa)
        self.client.force_login(self.empresa.usuario)

    def url(self, nombre):
        return reverse('espacios:' + nombre, args=[self.espacio.pk])

    def estado_guardado(self):
        return Espacio.objects.get(pk=self.espacio.pk).estado

    def test_mis_espacios_tiene_el_boton_eliminar(self):
        respuesta = self.client.get(reverse('espacios:mis_espacios'))
        self.assertContains(respuesta, self.url('eliminar_espacio'))

    def test_eliminar_muestra_el_pop_up_de_confirmacion(self):
        respuesta = self.client.get(self.url('eliminar_espacio'))
        self.assertContains(respuesta, servicio.MENSAJES['confirmar'] % self.espacio.nombre)
        self.assertContains(respuesta, 'Confirmar eliminación')
        self.assertEqual(self.estado_guardado(), Espacio.PUBLICADO)  # todavía no cambia nada

    def test_cp1_confirmar_elimina_el_espacio(self):
        respuesta = self.client.post(self.url('confirmar_eliminacion'), follow=True)
        self.assertRedirects(respuesta, reverse('espacios:mis_espacios'))
        self.assertContains(respuesta, servicio.MENSAJES['eliminado'])
        self.assertEqual(self.estado_guardado(), Espacio.INACTIVO)
        # ya no sale en Mis espacios ni en Buscar espacios
        self.assertNotContains(respuesta, self.url('eliminar_espacio'))
        buscar = self.client.get(reverse('espacios:buscar_espacios'))
        self.assertNotContains(buscar, self.espacio.nombre)

    def test_a1_cancelar_regresa_a_la_lista_sin_cambios(self):
        respuesta = self.client.get(self.url('eliminar_espacio'))
        self.assertContains(respuesta, 'href="%s">Cancelar' % reverse('espacios:mis_espacios'))
        self.assertEqual(self.estado_guardado(), Espacio.PUBLICADO)

    def test_a2_con_reservaciones_pendientes_no_se_elimina(self):
        crear_reservacion(self.espacio, dias=5)
        respuesta = self.client.get(self.url('eliminar_espacio'), follow=True)
        self.assertContains(respuesta, 'No se puede eliminar el espacio porque tiene reservaciones pendientes')
        respuesta = self.client.post(self.url('confirmar_eliminacion'), follow=True)
        self.assertContains(respuesta, 'No se puede eliminar el espacio porque tiene reservaciones pendientes')
        self.assertEqual(self.estado_guardado(), Espacio.PUBLICADO)

    def test_a3_espacio_de_otra_empresa(self):
        otro = Usuario.objects.create_user(
            correo='otra@ejemplo.com', password='Reserva2026-Hub', nombre='Otra',
            es_empresa=True, is_active=True,
        )
        Empresa.objects.create(usuario=otro, rfc='OTR010203AB1')
        self.client.force_login(otro)
        respuesta = self.client.post(self.url('confirmar_eliminacion'), follow=True)
        self.assertContains(respuesta, servicio.MENSAJES['no_disponible'])
        self.assertEqual(self.estado_guardado(), Espacio.PUBLICADO)

    def test_e1_falla_la_base_de_datos(self):
        with mock.patch.object(servicio, 'desactivar_espacio', side_effect=DatabaseError):
            respuesta = self.client.post(self.url('confirmar_eliminacion'), follow=True)
        self.assertContains(respuesta, servicio.MENSAJES['error'])
        self.assertEqual(self.estado_guardado(), Espacio.PUBLICADO)

    def test_un_cliente_no_puede_eliminar(self):
        cliente = Usuario.objects.create_user(
            correo='ana@ejemplo.com', password='Reserva2026-Hub', nombre='Ana', is_active=True,
        )
        self.client.force_login(cliente)
        self.assertEqual(self.client.post(self.url('confirmar_eliminacion')).status_code, 403)
        self.assertEqual(self.client.get(reverse('espacios:espacios_plataforma')).status_code, 403)


class AdministradorTests(TestCase):
    def setUp(self):
        self.espacio = crear_espacio(crear_empresa())
        admin = Usuario.objects.create_user(
            correo='admin@ejemplo.com', password='Reserva2026-Hub', nombre='Admin',
            is_active=True, is_staff=True,
        )
        self.client.force_login(admin)

    def test_ve_los_espacios_de_todas_las_empresas(self):
        respuesta = self.client.get(reverse('espacios:espacios_plataforma'))
        self.assertContains(respuesta, self.espacio.nombre)
        self.assertContains(respuesta, reverse('espacios:eliminar_espacio', args=[self.espacio.pk]))

    def test_cp2_elimina_el_espacio_de_una_empresa(self):
        url = reverse('espacios:confirmar_eliminacion', args=[self.espacio.pk])
        respuesta = self.client.post(url, follow=True)
        self.assertRedirects(respuesta, reverse('espacios:espacios_plataforma'))
        self.assertContains(respuesta, servicio.MENSAJES['eliminado'])
        self.assertEqual(Espacio.objects.get(pk=self.espacio.pk).estado, Espacio.INACTIVO)
