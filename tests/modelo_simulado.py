# ============================================================
# MODELO SIMULADO PARA LAS PRUEBAS
# Devuelve respuestas preparadas de antemano: no hace llamadas
# reales (ni de pago) a ningún modelo.
# ============================================================

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage
from langchain_core.outputs import ChatGeneration, ChatResult


class ModeloSimulado(BaseChatModel):
    """Modelo de chat que devuelve, en orden, las respuestas indicadas.

    Si una respuesta es una excepción, la lanza para simular un fallo.
    """

    respuestas: list
    llamadas: int = 0
    recibidos: list = []

    @property
    def _llm_type(self):
        return "simulado"

    def bind_tools(self, tools, **kwargs):
        return self

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        self.llamadas += 1
        self.recibidos.append(list(messages))

        if not self.respuestas:
            raise AssertionError("El grafo ha llamado al modelo más veces de las previstas.")

        respuesta = self.respuestas.pop(0)
        if isinstance(respuesta, Exception):
            raise respuesta

        return ChatResult(generations=[ChatGeneration(message=respuesta)])


def pedir_herramienta(nombre, argumentos, id_llamada="llamada-1"):
    """Respuesta del modelo que solicita una herramienta."""
    return AIMessage(
        content="",
        tool_calls=[{"name": nombre, "args": argumentos, "id": id_llamada}],
    )


def responder(texto):
    """Respuesta final del modelo, sin herramientas."""
    return AIMessage(content=texto)
