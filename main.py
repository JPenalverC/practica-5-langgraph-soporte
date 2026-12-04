# ============================================================
# PRÁCTICA 5 - LANGGRAPH: STATE MACHINES PARA AGENTES
# Asistente de soporte con memoria persistente y herramientas
#
# Uso:
#   python main.py --hilo cliente-ana
#   python main.py --hilo cliente-ana --pregunta "¿Cómo va mi ticket TCK-1001?"
# ============================================================

import argparse
import sqlite3
import time
from pathlib import Path

from langchain_core.messages import HumanMessage
from langgraph.checkpoint.sqlite import SqliteSaver

from soporte.configuracion import crear_modelo, obtener_model_id
from soporte.grafo import LIMITE_PASOS, construir_grafo

RUTA_MEMORIA = Path(__file__).resolve().parent / "memoria.db"


def abrir_memoria(ruta):
    """Abre la base de datos SQLite que guarda el estado de cada conversación."""
    conexion = sqlite3.connect(ruta, check_same_thread=False)
    return conexion, SqliteSaver(conexion)


def ejecutar_turno(grafo, hilo, pregunta):
    """Ejecuta un turno y muestra el camino seguido por el grafo."""

    config = {
        "configurable": {"thread_id": hilo},
        "recursion_limit": LIMITE_PASOS,
    }

    ruta = ["START"]
    inicio = time.perf_counter()

    print(f"\nUsuario: {pregunta}")

    # stream_mode="updates" devuelve lo que cambia cada nodo,
    # lo que nos permite mostrar el recorrido paso a paso.
    for paso in grafo.stream(
        {"messages": [HumanMessage(pregunta)]},
        config=config,
        stream_mode="updates",
    ):
        for nodo, cambios in paso.items():
            ruta.append(nodo)
            mostrar_paso(nodo, cambios or {})

    ruta.append("END")
    estado = grafo.get_state(config).values
    duracion = time.perf_counter() - inicio

    print(f"\nAsistente: {estado['messages'][-1].content}")
    print("\n  Ruta: " + " -> ".join(ruta))
    print(
        f"  Llamadas a herramientas en el turno: {estado['llamadas_herramientas']}"
        f" | Errores: {len(estado['errores'])}"
        f" | Mensajes en memoria: {len(estado['messages'])}"
        f" | Tiempo: {duracion:.2f} s"
    )
    for error in estado["errores"]:
        print(f"  Error controlado: {error}")


def mostrar_paso(nodo, cambios):
    """Muestra las decisiones relevantes de cada nodo."""
    for mensaje in cambios.get("messages", []):
        for llamada in getattr(mensaje, "tool_calls", None) or []:
            print(f"  [{nodo}] solicita {llamada['name']}({llamada['args']})")
        if mensaje.type == "tool":
            primera_linea = str(mensaje.content).splitlines()[0]
            print(f"  [{nodo}] {mensaje.name} ({mensaje.status}): {primera_linea}")


def main():
    argumentos = argparse.ArgumentParser(
        description="Asistente de soporte ficticio con LangGraph."
    )
    argumentos.add_argument(
        "--hilo", default="demo",
        help="thread_id de la conversación. Cada conversación usa uno distinto.",
    )
    argumentos.add_argument(
        "--pregunta",
        help="Ejecuta un único turno. Sin este argumento se abre un chat interactivo.",
    )
    argumentos.add_argument(
        "--db", type=Path, default=RUTA_MEMORIA,
        help="Archivo SQLite donde se guarda la memoria.",
    )
    opciones = argumentos.parse_args()

    conexion, memoria = abrir_memoria(opciones.db)

    try:
        grafo = construir_grafo(crear_modelo(), checkpointer=memoria)

        config = {"configurable": {"thread_id": opciones.hilo}}
        previos = grafo.get_state(config).values.get("messages", [])

        print("=" * 70)
        print("      ASISTENTE DE SOPORTE ACME CLOUD (FICTICIO) - LANGGRAPH")
        print("=" * 70)
        print(f"Modelo (MODEL_ID): {obtener_model_id()}")
        print(f"Memoria: {opciones.db.name} (SqliteSaver)")
        print(f"Conversación (thread_id): {opciones.hilo}")
        print(f"Mensajes recuperados de la memoria: {len(previos)}")

        if opciones.pregunta:
            ejecutar_turno(grafo, opciones.hilo, opciones.pregunta)
            return

        print("\nEscribe tu consulta. Escribe 'salir' para terminar.")
        while True:
            try:
                pregunta = input("\n> ").strip()
            except (EOFError, KeyboardInterrupt):
                break
            if pregunta.lower() in {"salir", "exit", "quit"}:
                break
            if pregunta:
                ejecutar_turno(grafo, opciones.hilo, pregunta)

    finally:
        conexion.close()


if __name__ == "__main__":
    main()
