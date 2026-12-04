# ============================================================
# DEMOSTRACIÓN DE LAS RUTAS DEL GRAFO (con el modelo real)
#
# Cada turno se ejecuta como un proceso independiente de main.py,
# es decir, el programa se reinicia entre turnos: la conversación
# solo puede continuar gracias a la memoria SQLite.
#
# La salida se guarda en ejemplos_rutas.txt.
#
# Ejecutar: python demo_rutas.py
# ============================================================

import os
import subprocess
import sys
from pathlib import Path

CARPETA = Path(__file__).resolve().parent
RUTA_DB = CARPETA / "demo_rutas.db"
RUTA_SALIDA = CARPETA / "ejemplos_rutas.txt"

DEMOSTRACIONES = [
    ("1. Respuesta directa (sin herramientas)",
     "cliente-ana", "Hola, ¿qué puedes hacer por mí?"),
    ("2. Uso de consultar_ticket",
     "cliente-ana", "¿Cómo va mi ticket TCK-1001?"),
    ("3. Pregunta que depende del turno anterior (tras reiniciar el programa)",
     "cliente-ana", "¿Y qué prioridad tiene?"),
    ("4. Uso de buscar_articulo",
     "cliente-ana", "No recuerdo cómo cambiar mi contraseña"),
    ("5. Identificador inexistente: respuesta controlada",
     "cliente-ana", "Tengo otro ticket, el TCK-9999. ¿Cómo va?"),
    ("6. Continuación tras reinicio: resumen de la conversación",
     "cliente-ana", "¿Qué tickets hemos consultado en esta conversación?"),
    ("7. Conversación separada (otro thread_id): no ve la de Ana",
     "cliente-luis", "¿Qué tickets hemos consultado en esta conversación?"),
]


def main():
    # Empezamos siempre con una memoria vacía para que la demo sea reproducible.
    RUTA_DB.unlink(missing_ok=True)

    entorno = {**os.environ, "PYTHONIOENCODING": "utf-8"}
    salida = []

    for titulo, hilo, pregunta in DEMOSTRACIONES:
        proceso = subprocess.run(
            [sys.executable, str(CARPETA / "main.py"),
             "--db", str(RUTA_DB), "--hilo", hilo, "--pregunta", pregunta],
            capture_output=True, text=True, encoding="utf-8", env=entorno, check=False,
        )

        bloque = f"\n{'#' * 70}\n# {titulo}\n{'#' * 70}\n{proceso.stdout}"
        if proceso.returncode != 0:
            bloque += f"\nERROR (código {proceso.returncode}):\n{proceso.stderr}"

        print(bloque)
        salida.append(bloque)

    RUTA_SALIDA.write_text("".join(salida), encoding="utf-8")
    RUTA_DB.unlink(missing_ok=True)
    print(f"\nSalida guardada en {RUTA_SALIDA.name}")


if __name__ == "__main__":
    main()
