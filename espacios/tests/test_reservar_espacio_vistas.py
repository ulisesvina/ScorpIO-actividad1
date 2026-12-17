"""Pruebas de las pantallas de Reservar espacio

Igual que en las pruebas del servicio, se hace como si hoy fuera el
18 de noviembre de 2026 y Google Calendar se simula.
"""
from unittest import mock

from django.core import mail
from django.test import TestCase
from django.urls import reverse

from cuentas.models import Usuario
from espacios.models import Espacio, Reservacion, Tarifa
from espacios.servicios import correo_reservacion, google_calendar
from espacios.servicios import reservar_espacio as servicio
from espacios.tests.test_modelos import crear_empresa
from espacios.tests.test_reservar_espacio_servicio import AHORA, crear_espacio_con_tarifa

# lo que manda el formulario: lunes 7/12/2026 de 10 a 12 con 8 personas
FORMULARIO = {'fecha': '2026-12-07', 'hora_inicio': '10:00', 'hora_fin': '12:00', 'cantidad_personas': '8'}


class ReservarEspacioVistasTests(TestCase):
    def setUp(self):
        self.empresa = crear_empresa()
        self.empresa.id_calendario = 'clinica@ejemplo.com'
        self.empresa.save()
        self.sala = crear_espacio_con_tarifa(
            self.empresa, 'Sala de juntas Central', 10, '350', Tarifa.POR_HORA, 'lunes', 9, 18,
        )
        self.cliente = Usuario.objects.create_user(
            correo='ana@ejemplo.com', password='Reserva2026-Hub', nombre='Ana', is_active=True,
        )
        self.client.force_login(self.cliente)
        # "hoy" fijo y Google Calendar simulado (libre y crea el evento)
        mock.patch('django.utils.timezone.now', return_value=AHORA).start()
        self.libre = mock.patch.object(google_calendar, 'verificar_disponibilidad', return_value=True).start()
        self.evento = mock.patch.object(google_calendar, 'crear_evento', return_value='evento1').start()
        self.addCleanup(mock.patch.stopall)

    def url(self, nombre, espacio=None):
        return reverse('espacios:' + nombre, args=[(espacio or self.sala).pk])

    def llenar(self, espacio=None, **cambios):
        datos = dict(FORMULARIO, **cambios)
        return self.client.post(self.url('reservar_espacio', espacio), datos)

    def pagar(self):
        self.llenar()
        return self.client.post(self.url('revisar_y_pagar'), follow=True)

    # --- permisos y botón ---

    def test_detalle_tiene_el_boton_para_el_cliente(self):
        respuesta = self.client.get(self.url('detalle_espacio'))
        self.assertContains(respuesta, 'href="%s">Reservar espacio' % self.url('reservar_espacio'))

    def test_empresa_no_puede_reservar(self):
        self.client.force_login(self.empresa.usuario)
        self.assertEqual(self.client.get(self.url('reservar_espacio')).status_code, 403)
        detalle = self.client.get(self.url('detalle_espacio'))
        self.assertNotContains(detalle, 'href="%s"' % self.url('reservar_espacio'))

    def test_requiere_sesion(self):
        self.client.logout()
        self.assertEqual(self.client.get(self.url('reservar_espacio')).status_code, 302)

    # --- flujo normal ---

    def test_formulario_por_hora(self):
        respuesta = self.client.get(self.url('reservar_espacio'))
        self.assertContains(respuesta, 'name="hora_inicio"')
        self.assertContains(respuesta, 'name="cantidad_personas"')
        self.assertNotContains(respuesta, 'name="horario"')

    def test_n1_continuar_muestra_el_resumen_con_el_total(self):
        respuesta = self.llenar()
        self.assertRedirects(respuesta, self.url('revisar_y_pagar'))
        resumen = self.client.get(self.url('revisar_y_pagar'))
        self.assertContains(resumen, '07/12/2026')
        self.assertContains(resumen, '10:00–12:00')
        self.assertContains(resumen, '$700.00 MXN')
        self.assertEqual(Reservacion.objects.count(), 0)  # todavía no se guarda nada

    def test_n1_pagar_crea_la_reservacion(self):
        respuesta = self.pagar()
        reservacion = Reservacion.objects.get()
        self.assertRedirects(respuesta, reverse('espacios:reservacion_confirmada', args=[reservacion.pk]))
        self.assertContains(respuesta, servicio.MENSAJES['confirmada'])
        self.assertContains(respuesta, '$700.00 MXN')
        self.assertEqual(reservacion.cliente, self.cliente)
        self.assertEqual(reservacion.estado, Reservacion.CONFIRMADA)
        self.assertEqual(len(mail.outbox), 1)
        self.assertNotIn('reservar_espacio', self.client.session)  # se limpia la sesión

    def test_n2_por_dia_se_escoge_un_horario(self):
        consultorio = crear_espacio_con_tarifa(
            self.empresa, 'Consultorio privado', 4, '1800', Tarifa.POR_DIA, 'sabado', 8, 18,
        )
        horario = consultorio.horarios.get()
        formulario = self.client.get(self.url('reservar_espacio', consultorio))
        self.assertContains(formulario, 'name="horario"')
        self.assertNotContains(formulario, 'name="hora_inicio"')
        datos = {'fecha': '2026-12-12', 'horario': horario.pk, 'cantidad_personas': '3'}
        self.client.post(self.url('reservar_espacio', consultorio), datos)
        resumen = self.client.get(self.url('revisar_y_pagar', consultorio))
        self.assertContains(resumen, '08:00–18:00')
        self.assertContains(resumen, '$1800.00 MXN')

    def test_modificar_conserva_los_datos(self):
        self.llenar()
        respuesta = self.client.get(self.url('reservar_espacio'))
        self.assertContains(respuesta, 'value="2026-12-07"')

    def test_revisar_sin_datos_regresa_al_formulario(self):
        self.assertRedirects(self.client.get(self.url('revisar_y_pagar')), self.url('reservar_espacio'))

    # --- flujos alternos ---

    def test_a1_campos_vacios(self):
        respuesta = self.llenar(fecha='', cantidad_personas='')
        self.assertContains(respuesta, servicio.MENSAJES['faltan_datos'], count=2)

    def test_a2_horario_fuera_del_espacio(self):
        respuesta = self.llenar(hora_inicio='19:00', hora_fin='20:00')
        self.assertContains(respuesta, servicio.MENSAJES['fecha_horario'])

    def test_a3_demasiadas_personas(self):
        respuesta = self.llenar(cantidad_personas='20')
        self.assertContains(respuesta, servicio.MENSAJES['personas'] % 10)

    def test_a4_horario_ya_reservado_sale_en_gris(self):
        self.pagar()
        respuesta = self.llenar(hora_inicio='11:00', hora_fin='13:00')
        self.assertContains(respuesta, servicio.MENSAJES['ya_reservado'])
        self.assertContains(respuesta, '<tr class="fila-desactivada"><td>10:00–12:00</td>')

    def test_a5_ocupado_en_google_calendar(self):
        self.libre.return_value = False
        respuesta = self.llenar()
        self.assertContains(respuesta, servicio.MENSAJES['ocupado_calendario'])

    def test_a6_alguien_reservo_antes_de_pagar(self):
        self.llenar()
        # otro cliente reserva el mismo horario mientras Ana revisa
        Reservacion.objects.create(
            espacio=self.sala, inicio=AHORA.replace(month=12, day=7, hour=10),
            fin=AHORA.replace(month=12, day=7, hour=12), cantidad_personas=2, estado=Reservacion.CONFIRMADA,
        )
        respuesta = self.client.post(self.url('revisar_y_pagar'), follow=True)
        self.assertRedirects(respuesta, self.url('reservar_espacio'))
        self.assertContains(respuesta, servicio.MENSAJES['ya_no_disponible'])
        self.assertEqual(Reservacion.objects.count(), 1)

    def test_a7_cancelar_no_guarda_nada(self):
        self.llenar()
        respuesta = self.client.post(self.url('descartar_reservacion'))
        self.assertRedirects(respuesta, self.url('detalle_espacio'))
        self.assertNotIn('reservar_espacio', self.client.session)
        self.assertEqual(Reservacion.objects.count(), 0)

    def test_a8_espacio_ya_no_disponible(self):
        self.sala.estado = Espacio.INACTIVO
        self.sala.save()
        respuesta = self.client.get(self.url('reservar_espacio'))
        self.assertRedirects(
            respuesta, reverse('espacios:buscar_espacios') + '?aviso=no_disponible', fetch_redirect_response=False,
        )

    def test_por_semana_todavia_no_se_puede(self):
        bodega = crear_espacio_con_tarifa(self.empresa, 'Bodega', 5, '9000', Tarifa.POR_SEMANA, 'lunes', 9, 18)
        respuesta = self.client.get(self.url('reservar_espacio', bodega))
        self.assertContains(respuesta, servicio.MENSAJES['por_semana'])
        self.assertNotContains(respuesta, 'name="fecha"')

    # --- excepciones ---

    def test_e2_falla_google_calendar_al_pagar(self):
        self.evento.side_effect = google_calendar.CalendarioNoDisponible()
        respuesta = self.pagar()
        self.assertContains(respuesta, servicio.MENSAJES['error_calendario'])
        self.assertEqual(Reservacion.objects.count(), 0)

    def test_e3_no_se_manda_el_correo(self):
        with mock.patch.object(correo_reservacion, 'send_mail', side_effect=Exception('sin servidor')):
            respuesta = self.pagar()
        self.assertContains(respuesta, servicio.MENSAJES['sin_correo'])
        self.assertEqual(Reservacion.objects.count(), 1)

    def test_otro_cliente_no_ve_la_reservacion(self):
        self.pagar()
        reservacion = Reservacion.objects.get()
        otro = Usuario.objects.create_user(
            correo='luis@ejemplo.com', password='Reserva2026-Hub', nombre='Luis', is_active=True,
        )
        self.client.force_login(otro)
        url = reverse('espacios:reservacion_confirmada', args=[reservacion.pk])
        self.assertEqual(self.client.get(url).status_code, 404)
