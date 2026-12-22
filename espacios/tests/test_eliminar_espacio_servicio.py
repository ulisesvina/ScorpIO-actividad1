"""Pruebas del servicio de Eliminar espacio (casos de prueba del documento)"""
from datetime import timedelta
from unittest import mock

from django.db import DatabaseError
from django.test import TestCase
from django.utils import timezone

from cuentas.models import Empresa, Usuario
from espacios.models import Espacio, Reservacion
from espacios.servicios import eliminar_espacio as servicio
from espacios.tests.test_modelos import DATOS_GENERALES, crear_empresa


def crear_espacio(empresa):
    espacio = Espacio().capturar_datos(DATOS_GENERALES, empresa)
    espacio.publicar()
    espacio.save()
    return espacio


def crear_reservacion(espacio, dias, estado=Reservacion.CONFIRMADA):
    # dias > 0 es una reservación que todavía no pasa, dias < 0 una que ya pasó
    inicio = timezone.now() + timedelta(days=dias)
    return Reservacion.objects.create(
        espacio=espacio, inicio=inicio, fin=inicio + timedelta(hours=2),
        cantidad_personas=4, estado=estado,
    )


class EliminarEspacioServicioTests(TestCase):
    def setUp(self):
        self.empresa = crear_empresa()
        self.espacio = crear_espacio(self.empresa)

        # otra empresa y un administrador
        otro = Usuario.objects.create_user(
            correo='otra@ejemplo.com', password='Reserva2026-Hub', nombre='Otra',
            es_empresa=True, is_active=True,
        )
        self.otra_empresa = Empresa.objects.create(usuario=otro, rfc='OTR010203AB1')
        self.admin = Usuario.objects.create_user(
            correo='admin@ejemplo.com', password='Reserva2026-Hub', nombre='Admin',
            is_active=True, is_staff=True,
        )

    def estado_guardado(self):
        return Espacio.objects.get(pk=self.espacio.pk).estado

    def test_cp1_la_empresa_elimina_su_espacio(self):
        servicio.desactivar_espacio(self.espacio.pk, self.empresa.usuario)
        self.assertEqual(self.estado_guardado(), Espacio.INACTIVO)

    def test_cp2_el_admin_elimina_uno_con_reservaciones_pasadas_o_canceladas(self):
        pasada = crear_reservacion(self.espacio, dias=-3)
        cancelada = crear_reservacion(self.espacio, dias=5, estado=Reservacion.CANCELADA)
        servicio.desactivar_espacio(self.espacio.pk, self.admin)
        self.assertEqual(self.estado_guardado(), Espacio.INACTIVO)
        # las reservaciones anteriores se quedan guardadas
        self.assertTrue(Reservacion.objects.filter(pk=pasada.pk).exists())
        self.assertTrue(Reservacion.objects.filter(pk=cancelada.pk).exists())

    def test_a2_no_se_elimina_con_reservaciones_pendientes(self):
        reservacion = crear_reservacion(self.espacio, dias=5)
        with self.assertRaises(servicio.TieneReservacionesVigentes) as error:
            servicio.desactivar_espacio(self.espacio.pk, self.empresa.usuario)
        self.assertIn(str(reservacion), str(error.exception))  # el mensaje trae las fechas
        self.assertEqual(self.estado_guardado(), Espacio.PUBLICADO)

    def test_a3_espacio_de_otra_empresa(self):
        with self.assertRaises(servicio.EspacioNoDisponible):
            servicio.desactivar_espacio(self.espacio.pk, self.otra_empresa.usuario)
        self.assertEqual(self.estado_guardado(), Espacio.PUBLICADO)

    def test_a3_espacio_ya_eliminado(self):
        servicio.desactivar_espacio(self.espacio.pk, self.empresa.usuario)
        with self.assertRaises(servicio.EspacioNoDisponible):
            servicio.desactivar_espacio(self.espacio.pk, self.empresa.usuario)

    def test_a3_espacio_que_no_existe(self):
        with self.assertRaises(servicio.EspacioNoDisponible):
            servicio.validar_permiso(9999, self.admin)

    def test_e1_falla_la_base_de_datos(self):
        with mock.patch.object(Espacio, 'save', side_effect=DatabaseError):
            with self.assertRaises(DatabaseError):
                servicio.desactivar_espacio(self.espacio.pk, self.empresa.usuario)
        self.assertEqual(self.estado_guardado(), Espacio.PUBLICADO)
