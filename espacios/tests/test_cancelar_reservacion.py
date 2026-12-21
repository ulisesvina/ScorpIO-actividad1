"""Pruebas de Cancelar reserva (flujo normal, alternativos y excepcionales)

Google Calendar se simula: ninguna prueba se conecta a Internet.
"""
from datetime import timedelta
from decimal import Decimal
from unittest import mock

from django.core import mail
from django.db import DatabaseError
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from cuentas.models import Usuario
from espacios.models import Espacio, Reservacion
from espacios.servicios import calendario_cancelacion, correo_cancelacion, google_calendar
from espacios.servicios import cancelar_reservacion as servicio
from espacios.servicios import reservar_espacio
from espacios.tests.test_modelos import crear_empresa

CLAVE = 'Reserva2026-Hub'


def crear_espacio(empresa, nombre='Sala de juntas Central'):
    return Espacio.objects.create(
        empresa=empresa, nombre=nombre, descripcion='Espacio de prueba', capacidad=10,
        direccion='Av. Reforma 123', estado=Espacio.PUBLICADO,
    )


def crear_reservacion(espacio, cliente, horas, estado=Reservacion.CONFIRMADA, id_evento='evento1'):
    """horas > 0 es una reservación que todavía no empieza, horas < 0 una que ya empezó"""
    inicio = timezone.now() + timedelta(hours=horas)
    return Reservacion.objects.create(
        espacio=espacio, cliente=cliente, inicio=inicio, fin=inicio + timedelta(hours=2),
        cantidad_personas=8, total=Decimal('700'), estado=estado, id_evento=id_evento,
    )


class Base(TestCase):
    def setUp(self):
        self.empresa = crear_empresa()
        self.empresa.id_calendario = 'clinica@ejemplo.com'
        self.empresa.save()
        self.espacio = crear_espacio(self.empresa)
        self.cliente = Usuario.objects.create_user(
            correo='ana@ejemplo.com', password=CLAVE, nombre='Ana', is_active=True,
        )
        self.otro = Usuario.objects.create_user(
            correo='luis@ejemplo.com', password=CLAVE, nombre='Luis', is_active=True,
        )
        self.eliminar = mock.patch.object(calendario_cancelacion, 'eliminar_evento').start()
        self.addCleanup(mock.patch.stopall)


class ServicioTests(Base):
    def test_n1_cancela_con_reembolso_completo(self):
        r = crear_reservacion(self.espacio, self.cliente, 48)
        resultado = servicio.cancelar_reservacion(r.pk, self.cliente)
        r.refresh_from_db()
        self.assertEqual(r.estado, Reservacion.CANCELADA)
        self.assertEqual(r.reembolso, Decimal('700'))
        self.assertIsNotNone(r.cancelada_en)
        self.assertEqual(r.id_evento, '')
        self.eliminar.assert_called_once_with('clinica@ejemplo.com', 'evento1')
        self.assertTrue(resultado.calendario_actualizado and resultado.correo_enviado)
        self.assertEqual(sorted(m.to[0] for m in mail.outbox), ['ana@ejemplo.com', 'clinica@ejemplo.com'])

    def test_n1_la_empresa_tambien_puede_cancelar(self):
        r = crear_reservacion(self.espacio, self.cliente, 48)
        servicio.cancelar_reservacion(r.pk, self.empresa.usuario)
        r.refresh_from_db()
        self.assertEqual(r.estado, Reservacion.CANCELADA)

    def test_el_horario_queda_libre(self):
        r = crear_reservacion(self.espacio, self.cliente, 48)
        self.assertTrue(reservar_espacio.verificar_conflictos(self.espacio, r.inicio, r.fin))
        servicio.cancelar_reservacion(r.pk, self.cliente)
        self.assertFalse(reservar_espacio.verificar_conflictos(self.espacio, r.inicio, r.fin))

    def test_a4_menos_de_24_horas_sin_reembolso(self):
        r = crear_reservacion(self.espacio, self.cliente, 1)
        servicio.cancelar_reservacion(r.pk, self.cliente)
        r.refresh_from_db()
        self.assertEqual(r.estado, Reservacion.CANCELADA)
        self.assertEqual(r.reembolso, Decimal('0'))

    def test_reembolso_segun_la_anticipacion(self):
        self.assertEqual(
            servicio.calcular_reembolso(crear_reservacion(self.espacio, self.cliente, 25)), Decimal('700'),
        )
        self.assertEqual(
            servicio.calcular_reembolso(crear_reservacion(self.espacio, self.cliente, 23)), Decimal('0'),
        )

    def test_a2_ya_inicio(self):
        r = crear_reservacion(self.espacio, self.cliente, -1)
        with self.assertRaises(servicio.ReservacionYaIniciada):
            servicio.cancelar_reservacion(r.pk, self.cliente)
        r.refresh_from_db()
        self.assertEqual(r.estado, Reservacion.CONFIRMADA)

    def test_a2_finalizada(self):
        r = crear_reservacion(self.espacio, self.cliente, 48, estado=Reservacion.FINALIZADA)
        with self.assertRaises(servicio.ReservacionYaIniciada):
            servicio.cancelar_reservacion(r.pk, self.cliente)

    def test_a3_ya_cancelada_no_duplica_reembolso(self):
        r = crear_reservacion(self.espacio, self.cliente, 48)
        servicio.cancelar_reservacion(r.pk, self.cliente)
        with self.assertRaises(servicio.ReservacionYaCancelada):
            servicio.cancelar_reservacion(r.pk, self.empresa.usuario)
        self.assertEqual(self.eliminar.call_count, 1)

    def test_otro_cliente_no_puede_cancelar(self):
        r = crear_reservacion(self.espacio, self.cliente, 48)
        with self.assertRaises(servicio.ReservacionNoEncontrada):
            servicio.cancelar_reservacion(r.pk, self.otro)

    def test_otra_empresa_no_puede_cancelar(self):
        r = crear_reservacion(self.espacio, self.cliente, 48)
        usuario = Usuario.objects.create_user(
            correo='otra@ejemplo.com', password=CLAVE, nombre='Otra', es_empresa=True, is_active=True,
        )
        from cuentas.models import Empresa
        Empresa.objects.create(usuario=usuario, rfc='OTR010203AB1')
        with self.assertRaises(servicio.ReservacionNoEncontrada):
            servicio.cancelar_reservacion(r.pk, usuario)

    def test_e1_falla_la_base_de_datos(self):
        r = crear_reservacion(self.espacio, self.cliente, 48)
        with mock.patch.object(Reservacion, 'save', side_effect=DatabaseError):
            with self.assertRaises(DatabaseError):
                servicio.cancelar_reservacion(r.pk, self.cliente)
        r.refresh_from_db()
        self.assertEqual(r.estado, Reservacion.CONFIRMADA)
        self.eliminar.assert_not_called()
        self.assertEqual(len(mail.outbox), 0)

    def test_e2_google_calendar_no_responde(self):
        self.eliminar.side_effect = google_calendar.CalendarioNoDisponible()
        r = crear_reservacion(self.espacio, self.cliente, 48)
        resultado = servicio.cancelar_reservacion(r.pk, self.cliente)
        r.refresh_from_db()
        self.assertEqual(r.estado, Reservacion.CANCELADA)
        self.assertFalse(resultado.calendario_actualizado)
        self.assertEqual(r.id_evento, 'evento1')  # queda pendiente de borrar a mano
        self.assertTrue(resultado.correo_enviado)

    def test_e3_falla_el_correo(self):
        r = crear_reservacion(self.espacio, self.cliente, 48)
        with mock.patch.object(correo_cancelacion, 'send_mail', side_effect=OSError):
            resultado = servicio.cancelar_reservacion(r.pk, self.cliente)
        r.refresh_from_db()
        self.assertEqual(r.estado, Reservacion.CANCELADA)
        self.assertFalse(resultado.correo_enviado)
        self.assertTrue(resultado.calendario_actualizado)

    def test_reservacion_sin_cliente_ni_evento(self):
        # asi quedan las que se crean desde /admin/
        r = crear_reservacion(self.espacio, None, 48, id_evento='')
        servicio.cancelar_reservacion(r.pk, self.empresa.usuario)
        self.eliminar.assert_not_called()
        self.assertEqual([m.to[0] for m in mail.outbox], ['clinica@ejemplo.com'])


class VistasTests(Base):
    def url(self, nombre, r):
        return reverse('espacios:' + nombre, args=[r.pk])

    def confirmar(self, r):
        return self.client.post(self.url('confirmar_cancelacion', r), follow=True)

    def test_lista_requiere_sesion(self):
        respuesta = self.client.get(reverse('espacios:mis_reservaciones'))
        self.assertEqual(respuesta.status_code, 302)

    def test_lista_del_cliente_solo_muestra_las_suyas(self):
        crear_reservacion(self.espacio, self.cliente, 48)
        ajena = crear_espacio(self.empresa, 'Consultorio ajeno')
        crear_reservacion(ajena, self.otro, 48)
        self.client.force_login(self.cliente)
        respuesta = self.client.get(reverse('espacios:mis_reservaciones'))
        self.assertContains(respuesta, 'Sala de juntas Central')
        self.assertNotContains(respuesta, 'Consultorio ajeno')

    def test_lista_de_la_empresa_muestra_las_de_sus_espacios(self):
        crear_reservacion(self.espacio, self.cliente, 48)
        self.client.force_login(self.empresa.usuario)
        respuesta = self.client.get(reverse('espacios:mis_reservaciones'))
        self.assertContains(respuesta, 'Cliente: Ana')

    def test_detalle_ofrece_cancelar(self):
        r = crear_reservacion(self.espacio, self.cliente, 48)
        self.client.force_login(self.cliente)
        respuesta = self.client.get(self.url('detalle_reservacion', r))
        self.assertContains(respuesta, self.url('cancelar_reservacion', r))
        self.assertContains(respuesta, 'Políticas de cancelación')

    def test_detalle_de_otro_cliente_es_404(self):
        r = crear_reservacion(self.espacio, self.cliente, 48)
        self.client.force_login(self.otro)
        self.assertEqual(self.client.get(self.url('detalle_reservacion', r)).status_code, 404)

    def test_popup_con_reembolso(self):
        r = crear_reservacion(self.espacio, self.cliente, 48)
        self.client.force_login(self.cliente)
        respuesta = self.client.get(self.url('cancelar_reservacion', r))
        self.assertContains(respuesta, '¿Seguro que deseas cancelar tu reservación en «Sala de juntas Central»')
        self.assertContains(respuesta, 'Se te reembolsarán $700.00 MXN')
        self.assertContains(respuesta, 'Confirmar cancelación')
        r.refresh_from_db()
        self.assertEqual(r.estado, Reservacion.CONFIRMADA)  # abrir el pop-up no cancela nada

    def test_a4_popup_sin_reembolso(self):
        r = crear_reservacion(self.espacio, self.cliente, 1)
        self.client.force_login(self.cliente)
        respuesta = self.client.get(self.url('cancelar_reservacion', r))
        self.assertContains(respuesta, servicio.MENSAJES['sin_reembolso'])

    def test_a1_volver_no_cambia_nada(self):
        r = crear_reservacion(self.espacio, self.cliente, 48)
        self.client.force_login(self.cliente)
        respuesta = self.client.get(self.url('cancelar_reservacion', r))
        self.assertContains(respuesta, 'href="%s">Volver' % self.url('detalle_reservacion', r))
        r.refresh_from_db()
        self.assertEqual(r.estado, Reservacion.CONFIRMADA)

    def test_n1_confirmar(self):
        r = crear_reservacion(self.espacio, self.cliente, 48)
        self.client.force_login(self.cliente)
        respuesta = self.confirmar(r)
        self.assertRedirects(respuesta, reverse('espacios:mis_reservaciones'))
        self.assertContains(respuesta, servicio.MENSAJES['cancelada'])
        self.assertContains(respuesta, 'Cancelada')
        r.refresh_from_db()
        self.assertEqual(r.estado, Reservacion.CANCELADA)

    def test_a2_ya_inicio(self):
        r = crear_reservacion(self.espacio, self.cliente, -1)
        self.client.force_login(self.cliente)
        self.assertContains(self.client.get(self.url('cancelar_reservacion', r), follow=True), servicio.MENSAJES['ya_inicio'])
        self.assertContains(self.confirmar(r), servicio.MENSAJES['ya_inicio'])
        r.refresh_from_db()
        self.assertEqual(r.estado, Reservacion.CONFIRMADA)

    def test_a2_el_boton_sale_desactivado(self):
        r = crear_reservacion(self.espacio, self.cliente, -1)
        self.client.force_login(self.cliente)
        respuesta = self.client.get(self.url('detalle_reservacion', r))
        self.assertNotContains(respuesta, self.url('cancelar_reservacion', r))
        self.assertContains(respuesta, 'disabled')

    def test_a3_ya_cancelada(self):
        r = crear_reservacion(self.espacio, self.cliente, 48, estado=Reservacion.CANCELADA)
        self.client.force_login(self.cliente)
        self.assertContains(self.confirmar(r), servicio.MENSAJES['ya_cancelada'])

    def test_a3_la_empresa_cancelo_mientras_el_cliente_veia_el_detalle(self):
        r = crear_reservacion(self.espacio, self.cliente, 48)
        servicio.cancelar_reservacion(r.pk, self.empresa.usuario)
        self.client.force_login(self.cliente)
        self.assertContains(self.confirmar(r), servicio.MENSAJES['ya_cancelada'])
        self.assertEqual(self.eliminar.call_count, 1)

    def test_e1_falla_la_base_de_datos(self):
        r = crear_reservacion(self.espacio, self.cliente, 48)
        self.client.force_login(self.cliente)
        with mock.patch.object(servicio, 'cancelar_reservacion', side_effect=DatabaseError):
            respuesta = self.confirmar(r)
        self.assertContains(respuesta, servicio.MENSAJES['error'])
        r.refresh_from_db()
        self.assertEqual(r.estado, Reservacion.CONFIRMADA)

    def test_e2_google_calendar(self):
        self.eliminar.side_effect = google_calendar.CalendarioNoDisponible()
        r = crear_reservacion(self.espacio, self.cliente, 48)
        self.client.force_login(self.cliente)
        self.assertContains(self.confirmar(r), servicio.MENSAJES['error_calendario'])

    def test_e3_correo(self):
        r = crear_reservacion(self.espacio, self.cliente, 48)
        self.client.force_login(self.cliente)
        with mock.patch.object(correo_cancelacion, 'send_mail', side_effect=OSError):
            respuesta = self.confirmar(r)
        self.assertContains(respuesta, servicio.MENSAJES['error_correo'])

    def test_confirmar_solo_por_post(self):
        r = crear_reservacion(self.espacio, self.cliente, 48)
        self.client.force_login(self.cliente)
        self.assertEqual(self.client.get(self.url('confirmar_cancelacion', r)).status_code, 405)

    def test_otro_cliente_no_puede_confirmar(self):
        r = crear_reservacion(self.espacio, self.cliente, 48)
        self.client.force_login(self.otro)
        self.assertEqual(self.client.post(self.url('confirmar_cancelacion', r)).status_code, 404)
        r.refresh_from_db()
        self.assertEqual(r.estado, Reservacion.CONFIRMADA)