"""Pruebas de los arreglos: cambiar una foto ya subida y el horario sugerido del paso 2."""
import io
import shutil
import tempfile
from datetime import date, datetime
from unittest import mock

from django.core.files.storage import default_storage
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import SimpleTestCase, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from PIL import Image

from espacios.servicios import google_calendar, siguiente_fecha
from espacios.tests.test_vistas import PASO_1, crear_empresa
from espacios.views import SESION_BORRADOR

MEDIA_PRUEBAS = tempfile.mkdtemp()
CALENDARIO = 'clinica@ejemplo.com'
# miércoles 25 de noviembre de 2026 a las 10:00
AHORA = timezone.make_aware(datetime(2026, 11, 25, 10, 0))


def imagen(nombre='sala.png', formato='PNG', color=(0, 0, 0)):
    contenido = io.BytesIO()
    Image.new('RGB', (2, 2), color).save(contenido, formato)
    return SimpleUploadedFile(nombre, contenido.getvalue())


@override_settings(MEDIA_ROOT=MEDIA_PRUEBAS)
class CambiarFotoTests(TestCase):
    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(MEDIA_PRUEBAS, ignore_errors=True)
        super().tearDownClass()

    def setUp(self):
        self.empresa = crear_empresa()
        self.client.force_login(self.empresa.usuario)
        # se sube una foto pero falta el nombre, así que se queda en el paso 1
        self.client.post(reverse('espacios:formulario_espacio'), {**PASO_1, 'nombre': '', 'fotografias': [imagen()]})
        self.foto_vieja = self.borrador()['fotografias'][0]

    def borrador(self):
        return self.client.session.get(SESION_BORRADOR, {})

    def test_la_pantalla_permite_hacer_clic_en_la_foto(self):
        respuesta = self.client.get(reverse('espacios:formulario_espacio'))
        self.assertContains(respuesta, 'name="cambiar_fotografia_0"')
        self.assertContains(respuesta, 'Clic para cambiar')

    def test_cambiar_foto_sin_perder_lo_escrito(self):
        respuesta = self.client.post(reverse('espacios:formulario_espacio'), {
            **PASO_1, 'nombre': 'Sala nueva', 'cambiar_fotografia_0': imagen('otra.jpg', 'JPEG'),
        })
        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, 'Sala nueva')        # el texto sigue ahí
        self.assertContains(respuesta, 'Av. Reforma 123')
        [foto] = self.borrador()['fotografias']
        self.assertEqual(foto['nombre_archivo'], 'otra.jpg')
        self.assertEqual(foto['formato'], 'JPEG')
        self.assertTrue(default_storage.exists(foto['ruta']))
        self.assertFalse(default_storage.exists(self.foto_vieja['ruta']))  # la anterior se borró

    def test_cambiar_por_un_archivo_que_no_es_imagen(self):
        falsa = SimpleUploadedFile('sala.jpg', b'esto no es una imagen')
        respuesta = self.client.post(reverse('espacios:formulario_espacio'), {**PASO_1, 'cambiar_fotografia_0': falsa})
        self.assertContains(respuesta, 'Verifique el formato de los archivos')
        self.assertEqual(self.borrador()['fotografias'], [self.foto_vieja])  # se queda la de antes

    def test_quitar_foto_sigue_funcionando(self):
        respuesta = self.client.post(reverse('espacios:formulario_espacio'), {**PASO_1, 'quitar_fotografia': '0'})
        self.assertContains(respuesta, 'Av. Reforma 123')
        self.assertEqual(self.borrador()['fotografias'], [])


class PrimerDiaLibreTests(SimpleTestCase):
    def buscar(self, ocupados=None, error=None):
        with mock.patch.object(google_calendar, 'consultar_eventos', return_value=ocupados or [], side_effect=error):
            return google_calendar.primer_dia_libre(CALENDARIO, ahora=AHORA)

    def evento(self, dia, hora_inicio, hora_fin):
        return (
            timezone.make_aware(datetime(2026, 11, dia, hora_inicio)),
            timezone.make_aware(datetime(2026, 11, dia, hora_fin)),
        )

    def test_sin_eventos_propone_manana(self):
        self.assertEqual(self.buscar(), date(2026, 11, 26))

    def test_salta_los_dias_ocupados(self):
        ocupados = [self.evento(26, 10, 12), self.evento(27, 9, 18)]
        self.assertEqual(self.buscar(ocupados), date(2026, 11, 28))

    def test_evento_fuera_de_9_a_18_no_cuenta(self):
        self.assertEqual(self.buscar([self.evento(26, 19, 21)]), date(2026, 11, 26))

    def test_si_google_no_responde_propone_manana(self):
        self.assertEqual(self.buscar(error=google_calendar.CalendarioNoDisponible()), date(2026, 11, 26))

    def test_sin_calendario_vinculado_propone_manana(self):
        self.assertEqual(google_calendar.primer_dia_libre('', ahora=AHORA), date(2026, 11, 26))


class HorarioSugeridoEnPantallaTests(TestCase):
    def setUp(self):
        self.empresa = crear_empresa()
        self.client.force_login(self.empresa.usuario)
        sesion = self.client.session
        sesion[SESION_BORRADOR] = {'datos_generales': {**PASO_1, 'capacidad': 10}, 'fotografias': []}
        sesion.save()

    def test_propone_el_dia_libre_y_no_el_lunes(self):
        # 1 de diciembre de 2026 es martes
        with mock.patch.object(siguiente_fecha, 'buscar_siguiente_fecha', return_value=date(2026, 12, 1)):
            respuesta = self.client.get(reverse('espacios:precio_y_horarios'))
        fila = respuesta.context['horarios_form'].forms[0]
        self.assertEqual(fila.initial['dia'], 'martes')
        self.assertEqual(fila.initial['hora_inicio'], '09:00')

    def test_si_ya_hay_horarios_no_se_cambian(self):
        sesion = self.client.session
        sesion[SESION_BORRADOR]['horarios'] = [
            {'dia': 'viernes', 'hora_inicio': '10:00', 'hora_fin': '14:00', 'activo': True, 'ocupado': False},
        ]
        sesion.save()
        with mock.patch.object(siguiente_fecha, 'buscar_siguiente_fecha') as buscar:
            respuesta = self.client.get(reverse('espacios:precio_y_horarios'))
        buscar.assert_not_called()
        self.assertEqual(respuesta.context['horarios_form'].forms[0].initial['dia'], 'viernes')


class AgregarHorarioTests(TestCase):
    # sin calendario vinculado la fila nueva sigue siendo el día siguiente (como en Editar espacio)
    def setUp(self):
        self.empresa = crear_empresa(id_calendario='')
        self.client.force_login(self.empresa.usuario)
        sesion = self.client.session
        sesion[SESION_BORRADOR] = {'datos_generales': {**PASO_1, 'capacidad': 10}, 'fotografias': []}
        sesion.save()

    def agregar(self, ultimo_dia):
        datos = {
            'precio': '200', 'periodo': 'dia', 'accion': 'agregar_horario',
            'form-TOTAL_FORMS': '1', 'form-INITIAL_FORMS': '1',
            'form-0-dia': ultimo_dia, 'form-0-hora_inicio': '09:00', 'form-0-hora_fin': '18:00',
            'form-0-disponible': 'on',
        }
        respuesta = self.client.post(reverse('espacios:precio_y_horarios'), datos)
        return respuesta.context['horarios_form'].forms[1]['dia'].value()

    def test_la_fila_nueva_es_el_dia_siguiente(self):
        self.assertEqual(self.agregar('lunes'), 'martes')

    def test_despues_del_domingo_sigue_el_lunes(self):
        self.assertEqual(self.agregar('domingo'), 'lunes')
