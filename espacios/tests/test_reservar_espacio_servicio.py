"""Pruebas de ReservarEspacioService (casos de prueba del documento)

Las fechas del documento (diciembre de 2026) se prueban como si hoy fuera
el 18 de noviembre de 2026. Google Calendar se simula.
"""
from datetime import date, datetime, time
from decimal import Decimal
from unittest import mock

from django.core import mail
from django.db import DatabaseError
from django.test import TestCase
from django.utils import timezone

from cuentas.models import Usuario
from espacios.models import Espacio, HorarioDisponible, Reservacion, Tarifa
from espacios.servicios import google_calendar, pago_simulado
from espacios.servicios import reservar_espacio as servicio
from espacios.tests.test_modelos import crear_empresa

AHORA = timezone.make_aware(datetime(2026, 11, 18, 10, 0))
LUNES = date(2026, 12, 7)
SABADO = date(2026, 12, 12)


def crear_espacio_con_tarifa(empresa, nombre, capacidad, precio, periodo, dia, inicio, fin):
    espacio = Espacio.objects.create(
        empresa=empresa, nombre=nombre, descripcion='Espacio de prueba', capacidad=capacidad,
        direccion='Av. Reforma 123', estado=Espacio.PUBLICADO,
    )
    Tarifa.objects.create(espacio=espacio, precio=Decimal(precio), periodo=periodo)
    HorarioDisponible.objects.create(espacio=espacio, dia=dia, hora_inicio=time(inicio), hora_fin=time(fin))
    return espacio


def datos(fecha=LUNES, inicio=10, fin=12, personas=8):
    return {'fecha': fecha, 'hora_inicio': time(inicio), 'hora_fin': time(fin), 'cantidad_personas': personas}


class ReservarEspacioTests(TestCase):
    def setUp(self):
        empresa = crear_empresa()
        empresa.id_calendario = 'clinica@ejemplo.com'
        empresa.save()
        self.sala = crear_espacio_con_tarifa(
            empresa, 'Sala de juntas Central', 10, '350', Tarifa.POR_HORA, 'lunes', 9, 18,
        )
        self.consultorio = crear_espacio_con_tarifa(
            empresa, 'Consultorio privado', 4, '1800', Tarifa.POR_DIA, 'sabado', 8, 18,
        )
        self.cliente = Usuario.objects.create_user(
            correo='ana@ejemplo.com', password='Reserva2026-Hub', nombre='Ana', is_active=True,
        )
        # Google Calendar simulado: libre y crea el evento
        self.libre = mock.patch.object(google_calendar, 'verificar_disponibilidad', return_value=True)
        self.evento = mock.patch.object(google_calendar, 'crear_evento', return_value='evento1')
        self.libre.start()
        self.evento.start()
        self.addCleanup(mock.patch.stopall)

    def reservar(self, espacio=None, **cambios):
        return servicio.crear_reservacion((espacio or self.sala).pk, datos(**cambios), self.cliente, ahora=AHORA)

    def revisar(self, espacio=None, **cambios):
        return servicio.revisar((espacio or self.sala).pk, datos(**cambios), ahora=AHORA)

    # --- flujo normal ---

    def test_n1_reserva_por_hora(self):
        _, _, _, total = self.revisar()
        self.assertEqual(total, Decimal('700.00'))
        reservacion, correo_enviado = self.reservar()
        self.assertEqual(reservacion.estado, Reservacion.CONFIRMADA)
        self.assertEqual(reservacion.total, Decimal('700.00'))
        self.assertEqual(reservacion.cliente, self.cliente)
        self.assertEqual(reservacion.id_evento, 'evento1')
        self.assertTrue(correo_enviado)
        self.assertEqual(len(mail.outbox), 1)

    def test_n2_reserva_por_dia(self):
        reservacion, _ = self.reservar(self.consultorio, fecha=SABADO, inicio=8, fin=18, personas=3)
        self.assertEqual(reservacion.total, Decimal('1800'))

    # --- flujos alternativos ---

    def test_a1_faltan_datos(self):
        with self.assertRaises(servicio.DatosInvalidos) as error:
            self.revisar(personas=None)
        self.assertEqual(error.exception.errores, {'cantidad_personas': 'Llena los campos obligatorios'})

    def test_a2_fecha_que_ya_paso(self):
        with self.assertRaises(servicio.DatosInvalidos) as error:
            self.revisar(fecha=date(2026, 11, 2))
        self.assertEqual(error.exception.errores['horario'], servicio.MENSAJES['fecha_horario'])

    def test_a2_fuera_del_horario_del_espacio(self):
        with self.assertRaises(servicio.DatosInvalidos):
            self.revisar(inicio=18, fin=20)

    def test_a2_hora_final_antes_que_la_inicial(self):
        with self.assertRaises(servicio.DatosInvalidos):
            self.revisar(inicio=12, fin=10)

    def test_a2_por_dia_tiene_que_ser_todo_el_horario(self):
        with self.assertRaises(servicio.DatosInvalidos):
            self.revisar(self.consultorio, fecha=SABADO, inicio=9, fin=12, personas=3)

    def test_a3_demasiadas_personas(self):
        with self.assertRaises(servicio.DatosInvalidos) as error:
            self.revisar(personas=12)
        self.assertEqual(error.exception.errores['cantidad_personas'], 'El número de personas debe ser de 1 a 10')

    def test_a3_cero_personas(self):
        with self.assertRaises(servicio.DatosInvalidos) as error:
            self.revisar(personas=0)
        self.assertIn('cantidad_personas', error.exception.errores)

    def test_a4_horario_ya_reservado(self):
        self.reservar()  # de 10:00 a 12:00
        with self.assertRaises(servicio.HorarioNoDisponible) as error:
            self.revisar(inicio=11, fin=13)
        self.assertEqual(str(error.exception), servicio.MENSAJES['ya_reservado'])

    def test_a5_ocupado_en_google_calendar(self):
        with mock.patch.object(google_calendar, 'verificar_disponibilidad', return_value=False):
            with self.assertRaises(servicio.HorarioNoDisponible) as error:
                self.revisar()
        self.assertEqual(str(error.exception), servicio.MENSAJES['ocupado_calendario'])

    def test_a6_dos_clientes_pagan_el_mismo_horario(self):
        self.reservar()  # el primero paga
        with mock.patch.object(pago_simulado, 'procesar_pago') as pago:
            with self.assertRaises(servicio.HorarioNoDisponible) as error:
                self.reservar()  # el segundo ya no puede
        self.assertEqual(str(error.exception), servicio.MENSAJES['ya_no_disponible'])
        pago.assert_not_called()
        self.assertEqual(Reservacion.objects.count(), 1)

    def test_a8_el_espacio_se_elimino(self):
        self.sala.desactivar()
        self.sala.save()
        with self.assertRaises(servicio.EspacioNoDisponible):
            self.revisar()

    def test_por_semana_no_se_puede(self):
        self.sala.tarifa.periodo = Tarifa.POR_SEMANA
        self.sala.tarifa.save()
        with self.assertRaises(servicio.DatosInvalidos) as error:
            self.revisar()
        self.assertEqual(error.exception.errores['tarifa'], servicio.MENSAJES['por_semana'])

    # --- flujos excepcionales ---

    def test_e1_falla_la_base_de_datos(self):
        with mock.patch.object(Reservacion, 'save', side_effect=DatabaseError):
            with mock.patch.object(pago_simulado, 'procesar_pago') as pago:
                with self.assertRaises(DatabaseError):
                    self.reservar()
        pago.assert_not_called()
        self.assertEqual(Reservacion.objects.count(), 0)

    def test_e2_google_no_responde_al_revisar(self):
        with mock.patch.object(
            google_calendar, 'verificar_disponibilidad', side_effect=google_calendar.CalendarioNoDisponible,
        ):
            with self.assertRaises(servicio.ErrorCalendario):
                self.revisar()

    def test_e2_google_no_responde_al_crear_el_evento(self):
        with mock.patch.object(google_calendar, 'crear_evento', side_effect=google_calendar.CalendarioNoDisponible):
            with mock.patch.object(pago_simulado, 'procesar_pago') as pago:
                with self.assertRaises(servicio.ErrorCalendario):
                    self.reservar()
        pago.assert_not_called()
        self.assertEqual(Reservacion.objects.count(), 0)  # no quedó nada a medias

    def test_e2_empresa_sin_calendario(self):
        empresa = self.sala.empresa
        empresa.id_calendario = ''
        empresa.save()
        with self.assertRaises(servicio.ErrorCalendario):
            self.revisar()

    def test_e3_no_se_pudo_mandar_el_correo(self):
        with mock.patch('espacios.servicios.correo_reservacion.send_mail', side_effect=OSError):
            reservacion, correo_enviado = self.reservar()
        self.assertFalse(correo_enviado)
        self.assertTrue(Reservacion.objects.filter(pk=reservacion.pk).exists())  # sí quedó confirmada
