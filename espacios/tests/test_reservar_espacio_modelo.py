"""Pruebas de Reservar espacio: campos nuevos de Reservacion y confirmar()"""
from datetime import timedelta
from decimal import Decimal

from django.test import TestCase
from django.utils import timezone

from cuentas.models import Usuario
from espacios.models import Reservacion
from espacios.tests.test_eliminar_espacio_servicio import crear_espacio
from espacios.tests.test_modelos import crear_empresa


class ReservacionClienteTests(TestCase):
    def setUp(self):
        self.espacio = crear_espacio(crear_empresa())
        self.cliente = Usuario.objects.create_user(
            correo='ana@ejemplo.com', password='Reserva2026-Hub', nombre='Ana', is_active=True,
        )
        self.inicio = timezone.now() + timedelta(days=2)

    def test_confirmar_cambia_el_estado(self):
        reservacion = Reservacion(estado=Reservacion.PENDIENTE)
        reservacion.confirmar()
        self.assertEqual(reservacion.estado, Reservacion.CONFIRMADA)

    def test_guarda_cliente_total_y_evento(self):
        reservacion = Reservacion.objects.create(
            espacio=self.espacio, cliente=self.cliente, inicio=self.inicio,
            fin=self.inicio + timedelta(hours=2), cantidad_personas=8,
            total=Decimal('700'), id_evento='abc123',
        )
        guardada = Reservacion.objects.get(pk=reservacion.pk)
        self.assertEqual(guardada.cliente, self.cliente)
        self.assertEqual(guardada.total, Decimal('700'))
        self.assertEqual(guardada.id_evento, 'abc123')
        self.assertIn(guardada, self.cliente.reservaciones.all())

    def test_sigue_funcionando_sin_cliente(self):
        # asi estaban las reservaciones de prueba de Editar espacio
        reservacion = Reservacion.objects.create(
            espacio=self.espacio, inicio=self.inicio, fin=self.inicio + timedelta(hours=1),
            cantidad_personas=2,
        )
        self.assertIsNone(reservacion.cliente)
        self.assertIsNone(reservacion.total)
