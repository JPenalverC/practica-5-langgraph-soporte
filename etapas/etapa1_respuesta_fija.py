# ============================================================
# ETAPA 1 - GRAFO SENCILLO CON RESPUESTA FIJA
# Estado + un nodo + inicio y final. Todavía sin modelo.
#
# Ejecutar: python etapas/etapa1_respuesta_fija.py
# ============================================================

from typing import Annotated, TypedDict

from langchain_core.messages import AIMessage, AnyMessage, HumanMessage
from langgraph.graph import END, START, StateGraph
from langgraph.graph.message import add_messages


# 1. ESTADO: mensajes, llamadas a herramientas y errores.
class Estado(TypedDict):
    messages: Annotated[list[AnyMessage], add_messages]
    llamadas_herramientas: int
    errores: list[str]


# 2. NODO: devuelve siempre la misma respuesta.
def responder(state: Estado) -> dict:
    return {"messages": [AIMessage("Hola, soy el asistente de soporte. ¿En qué puedo ayudarte?")]}


# 3. GRAFO: START -> responder -> END
constructor = StateGraph(Estado)
constructor.add_node("responder", responder)
constructor.add_edge(START, "responder")
constructor.add_edge("responder", END)
grafo = constructor.compile()


if __name__ == "__main__":
    resultado = grafo.invoke({
        "messages": [HumanMessage("Hola")],
        "llamadas_herramientas": 0,
        "errores": [],
    })

    print("ETAPA 1 - Respuesta fija")
    print("Ruta: START -> responder -> END")
    for mensaje in resultado["messages"]:
        print(f"  {mensaje.type}: {mensaje.content}")
    print(f"Llamadas a herramientas: {resultado['llamadas_herramientas']}")
    print(f"Errores: {resultado['errores']}")
