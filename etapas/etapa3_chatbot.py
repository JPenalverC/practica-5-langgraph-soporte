# ============================================================
# ETAPA 3 - CHATBOT DE SOPORTE CON DECISIÓN CONDICIONAL
# Instrucciones de soporte, varios turnos y una conexión
# condicional: el modelo responde directamente o pide una
# herramienta, se ejecuta y el resultado vuelve al modelo.
#
# La memoria todavía vive en RAM (MemorySaver): se pierde al
# cerrar el programa. La herramienta es una primera versión
# sin validación.
#
# Ejecutar: python etapas/etapa3_chatbot.py
# ============================================================

import sys
from pathlib import Path
from typing import Annotated, TypedDict

from langchain_core.messages import AnyMessage, HumanMessage, SystemMessage
from langchain_core.tools import tool
from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import START, StateGraph
from langgraph.graph.message import add_messages
from langgraph.prebuilt import ToolNode, tools_condition

sys.path.append(str(Path(__file__).resolve().parents[1]))
from soporte.configuracion import crear_modelo  # noqa: E402

TICKETS = {"TCK-1001": "en curso", "TCK-1003": "resuelto"}


@tool
def consultar_ticket(ticket_id: str) -> str:
    """Devuelve el estado de un ticket de soporte con formato TCK-0000."""
    return TICKETS.get(ticket_id, "ticket no encontrado")


INSTRUCCIONES = SystemMessage(
    "Eres el asistente de soporte de Acme Cloud (empresa ficticia). "
    "Responde en español y en una o dos frases. Usa consultar_ticket "
    "para preguntas sobre tickets; en otro caso responde directamente."
)

modelo = crear_modelo().bind_tools([consultar_ticket])


class Estado(TypedDict):
    messages: Annotated[list[AnyMessage], add_messages]
    llamadas_herramientas: int
    errores: list[str]


def asistente(state: Estado) -> dict:
    return {"messages": [modelo.invoke([INSTRUCCIONES] + state["messages"])]}


constructor = StateGraph(Estado)
constructor.add_node("asistente", asistente)
constructor.add_node("tools", ToolNode([consultar_ticket]))
constructor.add_edge(START, "asistente")
# tools_condition: si hay tool_calls va a "tools"; si no, a END.
constructor.add_conditional_edges("asistente", tools_condition)
constructor.add_edge("tools", "asistente")
grafo = constructor.compile(checkpointer=MemorySaver())


if __name__ == "__main__":
    config = {"configurable": {"thread_id": "etapa3"}}
    turnos = [
        "Hola, ¿qué puedes hacer?",
        "¿Cómo va mi ticket TCK-1003?",
        "Gracias, ¿entonces ya está solucionado?",
    ]

    print("ETAPA 3 - Chatbot con conexión condicional")
    for texto in turnos:
        ruta = ["START"]
        for paso in grafo.stream({"messages": [HumanMessage(texto)]}, config, stream_mode="updates"):
            ruta.extend(paso.keys())
        ruta.append("END")
        respuesta = grafo.get_state(config).values["messages"][-1].content
        print(f"\nUsuario: {texto}\nAsistente: {respuesta}\n  Ruta: {' -> '.join(ruta)}")
