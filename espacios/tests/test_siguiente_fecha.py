"""Pruebas de Verificar siguiente fecha disponible (casos de prueba CP1 a CP5)

Google Calendar se simula. "Hoy" es el lunes 30/11/2026 a las 8:00 como en CP1.
"""
from datetime import date, datetime
from unittest import mock

from django.test import SimpleTestCase, TestCase
from django.urls import reverse
from django.utils import timezone

from espacios.servicios import google_calendar, siguiente_fecha
from espacios.tests.test_vistas import PASO_1, crear_empresa
from espacios.views import SESION_BORRADOR

AHORA = timezone.make_aware(datetime(2026, 11, 30, 8, 0))


def evento(mes, dia, hora_inicio=0, hora_fin=23):
    return (
        timezone.make_aware(datetime(2026, mes, dia, hora_inicio)),
        timezone.make_aware(datetime(2026, mes, dia, hora_fin)),
    )


def todo_ocupado():
    """un evento cada día del 30/11 al 31/12"""
    dias = [(11, 30)] + [(12, dia) for dia in range(1, 32)]
    return [evento(mes, dia) for mes, dia in dias]


class BuscarSiguienteFechaTests(SimpleTestCase):
    def buscar(self, ocupados=(), excluir=(), ahora=AHORA):
        with mock.patch.object(google_calendar, 'consultar_eventos', return_value=list(ocupados)):
            return siguiente_fecha.buscar_siguiente_fecha('clinica@ejemplo.com', excluir, ahora)

    def test_busca_desde_hoy(self):
        self.assertEqual(self.buscar(), date(2026, 11, 30))

    def test_si_ya_empezo_el_horario_busca_desde_manana(self):
        tarde = timezone.make_aware(datetime(2026, 11, 30, 12, 0))
        self.assertEqual(self.buscar(ahora=tarde), date(2026, 12, 1))

    def test_cp1_hoy_ocupado_propone_martes(self):
        self.assertEqual(self.buscar([evento(11, 30)]), date(2026, 12, 1))

    def test_cp2_no_repite_un_dia_de_la_lista(self):
        self.assertEqual(self.buscar([evento(11, 30)], excluir=['martes']), date(2026, 12, 2))

    def test_cp3_todo_ocupado(self):
        self.assertIsNone(self.buscar(todo_ocupado()))

    def test_despues_del_31_de_diciembre_no_hay_fechas(self):
        enero = timezone.make_aware(datetime(2027, 1, 2, 8, 0))
        self.assertIsNone(self.buscar(ahora=enero))

    def test_texto_de_la_fecha(self):
        self.assertEqual(siguiente_fecha.fecha_con_texto(date(2026, 12, 1)), 'martes 1 de diciembre de 2026')


class SiguienteFechaEnPantallaTests(TestCase):
    def setUp(self):
        self.empresa = crear_empresa()
        self.client.force_login(self.empresa.usuario)
        sesion = self.client.session
        sesion[SESION_BORRADOR] = {'datos_generales': {**PASO_1, 'capacidad': 10}, 'fotografias': []}
        sesion.save()
        mock.patch('django.utils.timezone.now', return_value=AHORA).start()
        self.eventos = mock.patch.object(google_calendar, 'consultar_eventos', return_value=[evento(11, 30)]).start()
        self.addCleanup(mock.patch.stopall)

    def abrir(self):
        return self.client.get(reverse('espacios:precio_y_horarios'))

    def test_cp1_propone_la_siguiente_fecha_con_mensaje(self):
        respuesta = self.abrir()
        self.assertContains(respuesta, 'Siguiente fecha disponible: martes 1 de diciembre de 2026')
        fila = respuesta.context['horarios_form'].forms[0]
        self.assertEqual(fila.initial['dia'], 'martes')
        self.assertEqual(fila.initial['hora_inicio'], '09:00')
        self.assertEqual(fila.initial['hora_fin'], '18:00')

    def test_cp2_anadir_horario_propone_otro_dia_libre(self):
        datos = {
            'precio': '200', 'periodo': 'dia', 'accion': 'agregar_horario',
            'form-TOTAL_FORMS': '1', 'form-INITIAL_FORMS': '1',
            'form-0-dia': 'martes', 'form-0-hora_inicio': '09:00', 'form-0-hora_fin': '18:00',
            'form-0-disponible': 'on',
        }
        respuesta = self.client.post(reverse('espacios:precio_y_horarios'), datos)
        nueva = respuesta.context['horarios_form'].forms[1]
        self.assertEqual(nueva['dia'].value(), 'miercoles')
        self.assertContains(respuesta, 'Siguiente fecha disponible: miércoles 2 de diciembre de 2026')

    def test_cp3_sin_fechas_libres_deja_el_horario_vacio(self):
        self.eventos.return_value = todo_ocupado()
        respuesta = self.abrir()
        self.assertContains(respuesta, siguiente_fecha.MENSAJES['sin_fechas'])
        self.assertEqual(respuesta.context['horarios_form'].forms[0].initial['dia'], '')

    def test_cp4_sin_calendario_abre_vincular_y_al_regresar_busca_otra_vez(self):
        self.empresa.id_calendario = ''
        self.empresa.save()
        self.assertRedirects(self.abrir(), reverse('espacios:vincular_calendario'))
        # vincula el calendario y regresa a "Precio y disponibilidad"
        respuesta = self.client.post(reverse('espacios:vincular_calendario'), {'id_calendario': 'clinica@ejemplo.com'})
        self.assertRedirects(respuesta, reverse('espacios:precio_y_horarios'), fetch_redirect_response=False)
        self.assertContains(self.abrir(), 'Siguiente fecha disponible: martes 1 de diciembre de 2026')

    def test_cp5_google_no_responde(self):
        self.eventos.side_effect = google_calendar.CalendarioNoDisponible()
        respuesta = self.abrir()
        self.assertContains(respuesta, siguiente_fecha.MENSAJES['error'])
        self.assertEqual(respuesta.context['horarios_form'].forms[0].initial['dia'], '')
