# ============================================================
# PRUEBAS DEL GRAFO CON RESPUESTAS SIMULADAS
# Comprueban rutas, errores, límite de herramientas y memoria
# sin realizar llamadas reales al modelo.
# ============================================================

import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from langchain_core.messages import AIMessage, HumanMessage
from langgraph.checkpoint.memory import MemorySaver
from langgraph.checkpoint.sqlite import SqliteSaver

from soporte.grafo import (
    LIMITE_PASOS,
    MAX_LLAMADAS_POR_TURNO,
    MENSAJE_FALLO_MODELO,
    MENSAJE_LIMITE,
    construir_grafo,
)
from tests.modelo_simulado import ModeloSimulado, pedir_herramienta, responder


def ejecutar(grafo, texto, hilo="prueba"):
    """Ejecuta un turno y devuelve la ruta seguida y el estado final."""
    config = {"configurable": {"thread_id": hilo}, "recursion_limit": LIMITE_PASOS}
    ruta = []
    for paso in grafo.stream(
        {"messages": [HumanMessage(texto)]}, config=config, stream_mode="updates"
    ):
        ruta.extend(paso.keys())
    return ruta, grafo.get_state(config).values


def herramientas_del_turno(estado):
    return [m for m in estado["messages"] if m.type == "tool"]


class TestRutas(unittest.TestCase):

    def test_respuesta_directa(self):
        modelo = ModeloSimulado(respuestas=[responder("¡Hola! ¿En qué puedo ayudarte?")])
        grafo = construir_grafo(modelo, MemorySaver())

        ruta, estado = ejecutar(grafo, "Hola")

        self.assertEqual(ruta, ["inicio_turno", "asistente"])
        self.assertEqual(estado["llamadas_herramientas"], 0)
        self.assertEqual(estado["errores"], [])
        self.assertEqual(modelo.llamadas, 1)

    def test_usa_consultar_ticket(self):
        modelo = ModeloSimulado(respuestas=[
            pedir_herramienta("consultar_ticket", {"ticket_id": "TCK-1001"}),
            responder("Tu ticket está en curso."),
        ])
        grafo = construir_grafo(modelo, MemorySaver())

        ruta, estado = ejecutar(grafo, "¿Cómo va mi ticket TCK-1001?")

        self.assertEqual(ruta, ["inicio_turno", "asistente", "herramientas", "asistente"])
        self.assertIn("Estado: en curso", herramientas_del_turno(estado)[0].content)
        self.assertEqual(estado["llamadas_herramientas"], 1)

    def test_usa_buscar_articulo(self):
        modelo = ModeloSimulado(respuestas=[
            pedir_herramienta("buscar_articulo", {"tema": "vpn"}),
            responder("Instala el cliente de VPN."),
        ])
        grafo = construir_grafo(modelo, MemorySaver())

        ruta, estado = ejecutar(grafo, "¿Cómo configuro la VPN?")

        self.assertIn("herramientas", ruta)
        self.assertIn("Configurar la VPN", herramientas_del_turno(estado)[0].content)


class TestErroresControlados(unittest.TestCase):

    def comprobar_error_de_herramienta(self, nombre, argumentos, texto_esperado):
        modelo = ModeloSimulado(respuestas=[
            pedir_herramienta(nombre, argumentos),
            responder("No he podido completar la consulta."),
        ])
        grafo = construir_grafo(modelo, MemorySaver())

        ruta, estado = ejecutar(grafo, "consulta")

        resultado = herramientas_del_turno(estado)[0]
        self.assertEqual(resultado.status, "error")
        self.assertIn(texto_esperado, resultado.content)
        self.assertEqual(len(estado["errores"]), 1)
        # El grafo termina normalmente tras el error.
        self.assertEqual(ruta[-1], "asistente")
        self.assertEqual(modelo.llamadas, 2)

    def test_identificador_con_formato_invalido(self):
        self.comprobar_error_de_herramienta(
            "consultar_ticket", {"ticket_id": "abc"}, "argumentos no válidos"
        )

    def test_argumento_de_tipo_incorrecto(self):
        self.comprobar_error_de_herramienta(
            "consultar_ticket", {"ticket_id": 1001}, "argumentos no válidos"
        )

    def test_argumento_ausente(self):
        self.comprobar_error_de_herramienta(
            "buscar_articulo", {}, "argumentos no válidos"
        )

    def test_herramienta_inexistente(self):
        self.comprobar_error_de_herramienta(
            "cerrar_ticket", {"ticket_id": "TCK-1001"}, "no existe"
        )

    def test_fallo_interno_de_la_herramienta(self):
        with patch("soporte.herramientas.cargar_datos", side_effect=OSError("disco")):
            self.comprobar_error_de_herramienta(
                "consultar_ticket", {"ticket_id": "TCK-1001"}, "no está disponible"
            )

    def test_fallo_del_modelo(self):
        modelo = ModeloSimulado(respuestas=[TimeoutError("sin respuesta")])
        grafo = construir_grafo(modelo, MemorySaver())

        ruta, estado = ejecutar(grafo, "Hola")

        self.assertEqual(ruta, ["inicio_turno", "asistente"])
        self.assertEqual(estado["messages"][-1].content, MENSAJE_FALLO_MODELO)
        self.assertIn("TimeoutError", estado["errores"][0])


class TestLimiteDeHerramientas(unittest.TestCase):

    def test_agotamiento_del_limite(self):
        # El modelo pide herramientas sin parar: el grafo debe cortar.
        modelo = ModeloSimulado(respuestas=[
            pedir_herramienta("consultar_ticket", {"ticket_id": "TCK-1001"}, "c1"),
            pedir_herramienta("consultar_ticket", {"ticket_id": "TCK-1002"}, "c2"),
            pedir_herramienta("consultar_ticket", {"ticket_id": "TCK-1003"}, "c3"),
            responder("Esta respuesta nunca debe pedirse."),
        ])
        grafo = construir_grafo(modelo, MemorySaver())

        ruta, estado = ejecutar(grafo, "Consulta todos mis tickets")

        self.assertEqual(ruta, [
            "inicio_turno", "asistente", "herramientas", "asistente",
            "herramientas", "asistente", "limite",
        ])
        self.assertEqual(estado["llamadas_herramientas"], MAX_LLAMADAS_POR_TURNO)
        self.assertEqual(estado["messages"][-1].content, MENSAJE_LIMITE)
        # Solo 3 llamadas al modelo: no se provocan llamadas adicionales.
        self.assertEqual(modelo.llamadas, 3)
        self.assertEqual(len(modelo.respuestas), 1)
        # La tercera llamada no se ejecuta, pero queda respondida.
        tercera = herramientas_del_turno(estado)[-1]
        self.assertEqual(tercera.tool_call_id, "c3")
        self.assertIn("No ejecutada", tercera.content)

    def test_varias_llamadas_en_un_mismo_mensaje(self):
        tres_llamadas = AIMessage(content="", tool_calls=[
            {"name": "consultar_ticket", "args": {"ticket_id": f"TCK-100{i}"}, "id": f"c{i}"}
            for i in (1, 2, 3)
        ])
        modelo = ModeloSimulado(respuestas=[tres_llamadas, responder("Resumen de tickets.")])
        grafo = construir_grafo(modelo, MemorySaver())

        ruta, estado = ejecutar(grafo, "Consulta TCK-1001, TCK-1002 y TCK-1003")

        resultados = herramientas_del_turno(estado)
        self.assertEqual([r.status for r in resultados], ["success", "success", "error"])
        self.assertEqual(estado["llamadas_herramientas"], 2)
        self.assertEqual(modelo.llamadas, 2)

    def test_el_contador_se_reinicia_en_cada_turno(self):
        modelo = ModeloSimulado(respuestas=[
            pedir_herramienta("consultar_ticket", {"ticket_id": "TCK-1001"}, "c1"),
            pedir_herramienta("consultar_ticket", {"ticket_id": "TCK-1002"}, "c2"),
            pedir_herramienta("consultar_ticket", {"ticket_id": "TCK-1003"}, "c3"),
            responder("Nuevo turno sin herramientas."),
        ])
        grafo = construir_grafo(modelo, MemorySaver())

        ejecutar(grafo, "Primer turno")
        ruta, estado = ejecutar(grafo, "Segundo turno")

        self.assertEqual(ruta, ["inicio_turno", "asistente"])
        self.assertEqual(estado["llamadas_herramientas"], 0)
        self.assertEqual(estado["errores"], [])


class TestMemoriaPersistente(unittest.TestCase):

    def setUp(self):
        # Las limpiezas se ejecutan en orden inverso: primero se cierran
        # las conexiones SQLite y después se borra la carpeta temporal.
        carpeta = tempfile.TemporaryDirectory()
        self.addCleanup(carpeta.cleanup)
        self.ruta_db = Path(carpeta.name) / "memoria.db"

    def abrir_grafo(self, modelo):
        conexion = sqlite3.connect(self.ruta_db, check_same_thread=False)
        self.addCleanup(conexion.close)
        return construir_grafo(modelo, SqliteSaver(conexion))

    def test_continua_tras_reiniciar(self):
        # Primera "ejecución del programa".
        grafo = self.abrir_grafo(ModeloSimulado(respuestas=[
            pedir_herramienta("consultar_ticket", {"ticket_id": "TCK-1002"}),
            responder("Está pendiente de aprobación."),
        ]))
        ejecutar(grafo, "¿Cómo va el ticket TCK-1002?", hilo="ana")

        # Segunda ejecución: nuevo grafo y nueva conexión al mismo archivo.
        modelo = ModeloSimulado(respuestas=[responder("Tiene prioridad baja.")])
        grafo = self.abrir_grafo(modelo)
        _, estado = ejecutar(grafo, "¿Y qué prioridad tiene?", hilo="ana")

        # El modelo recibe el turno anterior, incluido el resultado de la herramienta.
        contexto = " ".join(str(m.content) for m in modelo.recibidos[0])
        self.assertIn("TCK-1002", contexto)
        self.assertIn("Prioridad: baja", contexto)
        self.assertEqual(len(estado["messages"]), 6)

    def test_dos_conversaciones_no_se_mezclan(self):
        grafo = self.abrir_grafo(ModeloSimulado(respuestas=[
            responder("Hola Ana."), responder("Hola Luis."),
        ]))

        ejecutar(grafo, "Soy Ana", hilo="ana")
        _, estado_luis = ejecutar(grafo, "Soy Luis", hilo="luis")

        textos_luis = [m.content for m in estado_luis["messages"]]
        self.assertEqual(textos_luis, ["Soy Luis", "Hola Luis."])


if __name__ == "__main__":
    unittest.main(verbosity=2)
