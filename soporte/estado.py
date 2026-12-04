# ============================================================
# ESTADO DEL GRAFO
# ============================================================

from typing import Annotated, TypedDict

from langchain_core.messages import AnyMessage
from langgraph.graph.message import add_messages


class EstadoSoporte(TypedDict):
    """Información que viaja por todos los nodos del grafo."""

    # Historial de la conversación. El reducer add_messages
    # añade los mensajes nuevos en lugar de sustituir la lista.
    messages: Annotated[list[AnyMessage], add_messages]

    # Llamadas a herramientas realizadas en el turno actual.
    # Se reinicia a 0 al comenzar cada turno.
    llamadas_herramientas: int

    # Errores controlados producidos en el turno actual
    # (argumentos inválidos, fallos de herramientas o del modelo).
    errores: list[str]
