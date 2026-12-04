# ============================================================
# ETAPA 2 - LA RESPUESTA FIJA SE SUSTITUYE POR EL MODELO
# Mismo grafo que la etapa 1; el nodo ahora llama al modelo
# configurado en MODEL_ID.
#
# Ejecutar: python etapas/etapa2_modelo_real.py
# ============================================================

import sys
from pathlib import Path
from typing import Annotated, TypedDict

from langchain_core.messages import AnyMessage, HumanMessage
from langgraph.graph import END, START, StateGraph
from langgraph.graph.message import add_messages

# Permite importar el paquete soporte al ejecutar desde la raíz.
sys.path.append(str(Path(__file__).resolve().parents[1]))
from soporte.configuracion import crear_modelo, obtener_model_id  # noqa: E402

modelo = crear_modelo()


class Estado(TypedDict):
    messages: Annotated[list[AnyMessage], add_messages]
    llamadas_herramientas: int
    errores: list[str]


# El único cambio respecto a la etapa 1: llamada real al modelo.
def responder(state: Estado) -> dict:
    return {"messages": [modelo.invoke(state["messages"])]}


constructor = StateGraph(Estado)
constructor.add_node("responder", responder)
constructor.add_edge(START, "responder")
constructor.add_edge("responder", END)
grafo = constructor.compile()


if __name__ == "__main__":
    resultado = grafo.invoke({
        "messages": [HumanMessage("Hola, preséntate en una frase.")],
        "llamadas_herramientas": 0,
        "errores": [],
    })

    print(f"ETAPA 2 - Llamada real al modelo ({obtener_model_id()})")
    print("Ruta: START -> responder -> END")
    for mensaje in resultado["messages"]:
        print(f"  {mensaje.type}: {mensaje.content}")
