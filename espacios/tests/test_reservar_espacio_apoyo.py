"""Pruebas de los servicios de apoyo de Reservar espacio: pago, correo y Google Calendar"""
from datetime import datetime
from decimal import Decimal
from unittest import mock

from django.core import mail
from django.test import TestCase, override_settings
from django.utils import timezone

from cuentas.models import Usuario
from espacios.models import Reservacion
from espacios.servicios import correo_reservacion, pago_simulado
from espacios.servicios import google_calendar as calendario
from espacios.tests.test_eliminar_espacio_servicio import crear_espacio
from espacios.tests.test_google_calendar import cliente_con, horario, ocupado
from espacios.tests.test_modelos import crear_empresa

ID_CALENDARIO = 'clinica@ejemplo.com'  # el mismo que usan las pruebas de Publicar
AHORA = timezone.make_aware(datetime(2026, 11, 18, 10, 0))


def hora(dia, h):
    """fecha y hora de diciembre de 2026 en la zona de la Ciudad de México"""
    return timezone.make_aware(datetime(2026, 12, dia, h, 0))


class PagoSimuladoTests(TestCase):
    def test_el_pago_se_aprueba(self):
        folio = pago_simulado.procesar_pago(Decimal('700'))
        self.assertTrue(folio.startswith('PRUEBA-'))

    def test_total_cero_no_se_cobra(self):
        with self.assertRaises(pago_simulado.PagoRechazado):
            pago_simulado.procesar_pago(Decimal('0'))


class DatosDePrueba(TestCase):
    """una empresa con Google Calendar, un espacio y un cliente"""

    def setUp(self):
        empresa = crear_empresa()
        empresa.id_calendario = ID_CALENDARIO
        empresa.save()
        self.espacio = crear_espacio(empresa)
        self.cliente = Usuario.objects.create_user(
            correo='ana@ejemplo.com', password='Reserva2026-Hub', nombre='Ana', is_active=True,
        )

    def reservar(self, inicio, fin, id_evento='evento1'):
        return Reservacion.objects.create(
            espacio=self.espacio, cliente=self.cliente, inicio=inicio, fin=fin,
            cantidad_personas=8, total=Decimal('700'), estado=Reservacion.CONFIRMADA,
            id_evento=id_evento,
        )


class CorreoReservacionTests(DatosDePrueba):
    def test_manda_el_correo_al_cliente(self):
        reservacion = self.reservar(hora(7, 10), hora(7, 12))
        self.assertTrue(correo_reservacion.enviar_confirmacion_reservacion(reservacion))
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ['ana@ejemplo.com'])
        self.assertIn('07/12/2026', mail.outbox[0].body)
        self.assertIn('$700.00', mail.outbox[0].body)

    def test_e3_si_falla_el_correo_regresa_false(self):
        reservacion = self.reservar(hora(7, 10), hora(7, 12))
        with mock.patch.object(correo_reservacion, 'send_mail', side_effect=OSError):
            self.assertFalse(correo_reservacion.enviar_confirmacion_reservacion(reservacion))


@override_settings(GOOGLE_CALENDAR_CREDENCIALES='/ruta/llave.json')
class GoogleCalendarReservarTests(DatosDePrueba):
    def verificar(self, respuesta=None, error=None):
        with mock.patch.object(calendario, '_cliente', return_value=cliente_con(respuesta, error)):
            return calendario.verificar_disponibilidad(ID_CALENDARIO, hora(7, 10), hora(7, 12))

    def test_horario_libre(self):
        self.assertTrue(self.verificar({'calendars': {ID_CALENDARIO: {'busy': []}}}))

    def test_a5_horario_ocupado(self):
        self.assertFalse(self.verificar(ocupado('2026-12-07T09:00:00-06:00', '2026-12-07T11:00:00-06:00')))

    def test_e2_google_no_responde(self):
        with self.assertRaises(calendario.CalendarioNoDisponible):
            self.verificar(error=OSError('sin red'))

    def test_no_cuenta_el_evento_de_una_reservacion_propia(self):
        # el evento de Google es justo una reservación que ya se hizo en Reserva-Hub
        self.reservar(hora(7, 10), hora(7, 12))
        self.assertTrue(self.verificar(ocupado('2026-12-07T10:00:00-06:00', '2026-12-07T12:00:00-06:00')))

    def test_al_sincronizar_las_reservaciones_no_ocupan_el_horario(self):
        # el lunes 7 tiene una reservación: el horario de los lunes no debe quedar ocupado
        self.reservar(hora(7, 10), hora(7, 12))
        respuesta = ocupado('2026-12-07T10:00:00-06:00', '2026-12-07T12:00:00-06:00')
        with mock.patch.object(calendario, '_cliente', return_value=cliente_con(respuesta)):
            ocupados = calendario.revisar_horarios(ID_CALENDARIO, [horario('lunes')], ahora=AHORA)
        self.assertEqual(ocupados, [])

    def test_crear_evento_regresa_su_id(self):
        reservacion = self.reservar(hora(7, 10), hora(7, 12), id_evento='')
        cliente = mock.Mock()
        cliente.events.return_value.insert.return_value.execute.return_value = {'id': 'abc123'}
        with mock.patch.object(calendario, '_cliente', return_value=cliente):
            self.assertEqual(calendario.crear_evento(ID_CALENDARIO, reservacion), 'abc123')
        evento = cliente.events.return_value.insert.call_args.kwargs['body']
        self.assertIn(self.espacio.nombre, evento['summary'])

    def test_e2_no_se_pudo_crear_el_evento(self):
        reservacion = self.reservar(hora(7, 10), hora(7, 12), id_evento='')
        cliente = mock.Mock()
        cliente.events.return_value.insert.return_value.execute.side_effect = OSError('sin permiso')
        with mock.patch.object(calendario, '_cliente', return_value=cliente):
            with self.assertRaises(calendario.CalendarioNoDisponible):
                calendario.crear_evento(ID_CALENDARIO, reservacion)

    @override_settings(GOOGLE_CALENDAR_CREDENCIALES='')
    def test_e2_sin_llave_configurada(self):
        reservacion = self.reservar(hora(7, 10), hora(7, 12), id_evento='')
        with self.assertRaises(calendario.CalendarioNoDisponible):
            calendario.crear_evento(ID_CALENDARIO, reservacion)
