# ============================================================
# PRUEBAS DE LAS HERRAMIENTAS (sin modelo)
# ============================================================

import unittest
from unittest.mock import patch

from pydantic import ValidationError

from soporte.herramientas import (
    RUTA_DATOS,
    ArgumentoInvalido,
    buscar_articulo,
    consultar_ticket,
)


class TestConsultarTicket(unittest.TestCase):

    def test_ticket_existente(self):
        resultado = consultar_ticket.invoke({"ticket_id": "TCK-1001"})
        self.assertIn("Estado: en curso", resultado)
        self.assertIn("Prioridad: alta", resultado)

    def test_normaliza_mayusculas_y_espacios(self):
        resultado = consultar_ticket.invoke({"ticket_id": "  tck-1003 "})
        self.assertIn("Ticket TCK-1003", resultado)

    def test_ticket_inexistente_respuesta_controlada(self):
        resultado = consultar_ticket.invoke({"ticket_id": "TCK-9999"})
        self.assertIn("No existe ningún ticket", resultado)

    def test_formatos_invalidos(self):
        for valor in ["1001", "TCK-1", "TCK-10010", "", "TCK-1001; DROP TABLE"]:
            with self.subTest(valor=valor):
                with self.assertRaises(ArgumentoInvalido):
                    consultar_ticket.invoke({"ticket_id": valor})

    def test_tipo_incorrecto(self):
        with self.assertRaises(ValidationError):
            consultar_ticket.invoke({"ticket_id": 1001})

    def test_argumento_ausente(self):
        with self.assertRaises(ValidationError):
            consultar_ticket.invoke({"id": "TCK-1001"})


class TestBuscarArticulo(unittest.TestCase):

    def test_articulo_existente_con_y_sin_tildes(self):
        for tema in ["contraseña", "contrasena", "Contraseña olvidada"]:
            with self.subTest(tema=tema):
                resultado = buscar_articulo.invoke({"tema": tema})
                self.assertIn("Cambiar o recuperar la contraseña", resultado)

    def test_articulo_inexistente_respuesta_controlada(self):
        resultado = buscar_articulo.invoke({"tema": "astronautas"})
        self.assertIn("No hay ningún artículo", resultado)
        self.assertIn("Temas disponibles", resultado)

    def test_temas_invalidos(self):
        for tema in ["", "   ", "x" * 61, "import os; os.remove('a')", "<script>"]:
            with self.subTest(tema=tema):
                with self.assertRaises(ArgumentoInvalido):
                    buscar_articulo.invoke({"tema": tema})


class TestSoloLectura(unittest.TestCase):

    def test_las_herramientas_no_modifican_los_datos(self):
        antes = RUTA_DATOS.read_bytes()
        consultar_ticket.invoke({"ticket_id": "TCK-1002"})
        buscar_articulo.invoke({"tema": "vpn"})
        self.assertEqual(antes, RUTA_DATOS.read_bytes())

    def test_fallo_al_leer_los_datos(self):
        with patch("soporte.herramientas.cargar_datos", side_effect=OSError("disco no disponible")):
            with self.assertRaises(OSError):
                consultar_ticket.invoke({"ticket_id": "TCK-1001"})


if __name__ == "__main__":
    unittest.main(verbosity=2)
