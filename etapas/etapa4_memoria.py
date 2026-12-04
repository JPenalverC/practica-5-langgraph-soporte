# ============================================================
# ETAPA 4 - MEMORIA PERSISTENTE CON SQLITESAVER
# El chatbot de la etapa 3 guarda su estado en SQLite, de modo
# que la conversación continúa tras reiniciar el programa.
# Cada conversación usa un thread_id distinto.
#
# Ejecutar dos veces seguidas:
#   python etapas/etapa4_memoria.py --hilo ana --pregunta "Me llamo Ana"
#   python etapas/etapa4_memoria.py --hilo ana --pregunta "¿Cómo me llamo?"
#   python etapas/etapa4_memoria.py --hilo luis --pregunta "¿Cómo me llamo?"
# ============================================================

import argparse
import sqlite3
import sys
from pathlib import Path
from typing import Annotated, TypedDict

from langchain_core.messages import AnyMessage, HumanMessage, SystemMessage
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import END, START, StateGraph
from langgraph.graph.message import add_messages

sys.path.append(str(Path(__file__).resolve().parents[1]))
from soporte.configuracion import crear_modelo  # noqa: E402

RUTA_DB = Path(__file__).resolve().parent / "etapa4_memoria.db"

INSTRUCCIONES = SystemMessage(
    "Eres el asistente de soporte de Acme Cloud (empresa ficticia). "
    "Responde en español y en una o dos frases. Usa solo la información "
    "de esta conversación; si no la tienes, dilo."
)

modelo = crear_modelo()


class Estado(TypedDict):
    messages: Annotated[list[AnyMessage], add_messages]
    llamadas_herramientas: int
    errores: list[str]


def asistente(state: Estado) -> dict:
    return {"messages": [modelo.invoke([INSTRUCCIONES] + state["messages"])]}


constructor = StateGraph(Estado)
constructor.add_node("asistente", asistente)
constructor.add_edge(START, "asistente")
constructor.add_edge("asistente", END)


if __name__ == "__main__":
    argumentos = argparse.ArgumentParser()
    argumentos.add_argument("--hilo", default="ana")
    argumentos.add_argument("--pregunta", default="¿Qué te he contado hasta ahora?")
    opciones = argumentos.parse_args()

    # La diferencia con la etapa 3: el checkpointer escribe en un archivo.
    conexion = sqlite3.connect(RUTA_DB, check_same_thread=False)
    grafo = constructor.compile(checkpointer=SqliteSaver(conexion))
    config = {"configurable": {"thread_id": opciones.hilo}}

    previos = len(grafo.get_state(config).values.get("messages", []))
    resultado = grafo.invoke({"messages": [HumanMessage(opciones.pregunta)]}, config)
    conexion.close()

    print("ETAPA 4 - Memoria persistente (SqliteSaver)")
    print(f"thread_id: {opciones.hilo} | mensajes recuperados: {previos}")
    print(f"Usuario: {opciones.pregunta}")
    print(f"Asistente: {resultado['messages'][-1].content}")
