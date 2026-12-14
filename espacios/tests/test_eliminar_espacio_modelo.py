"""Pruebas de Eliminar espacio: estado inactivo del Espacio"""
from django.test import TestCase

from espacios.models import Espacio
from espacios.tests.test_modelos import DATOS_GENERALES, crear_empresa


class DesactivarEspacioTests(TestCase):
    def setUp(self):
        # un espacio publicado de prueba
        self.empresa = crear_empresa()
        self.espacio = Espacio().capturar_datos(DATOS_GENERALES, self.empresa)
        self.espacio.publicar()
        self.espacio.save()

    def test_queda_inactivo(self):
        self.espacio.desactivar()
        self.assertEqual(self.espacio.estado, Espacio.INACTIVO)

    def test_ya_no_esta_disponible(self):
        # si no está disponible ya no sale en el catálogo ni se puede editar
        self.espacio.desactivar()
        self.assertFalse(self.espacio.esta_disponible())

    def test_no_se_borra_de_la_base(self):
        self.espacio.desactivar()
        self.espacio.save()
        guardado = Espacio.objects.get(pk=self.espacio.pk)
        self.assertEqual(guardado.estado, Espacio.INACTIVO)
        self.assertEqual(guardado.empresa, self.empresa)
