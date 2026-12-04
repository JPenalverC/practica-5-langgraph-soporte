# ============================================================
# ESQUEMA DEL GRAFO
# Genera grafo.mmd (Mermaid, local) y grafo.png.
# El PNG se renderiza con el servicio web mermaid.ink; si no hay
# conexión, se conserva igualmente el archivo .mmd.
#
# Ejecutar: python dibujar_grafo.py
# ============================================================

from pathlib import Path

from soporte.configuracion import crear_modelo
from soporte.grafo import construir_grafo

CARPETA = Path(__file__).resolve().parent

# Crear el modelo no realiza ninguna llamada: solo se dibuja la estructura.
esquema = construir_grafo(crear_modelo()).get_graph()

(CARPETA / "grafo.mmd").write_text(esquema.draw_mermaid(), encoding="utf-8")
print("Guardado grafo.mmd")

try:
    png = esquema.draw_mermaid_png(max_retries=5, retry_delay=2.0)
    (CARPETA / "grafo.png").write_bytes(png)
    print("Guardado grafo.png")
except Exception as error:
    print(f"No se pudo generar grafo.png ({type(error).__name__}). Usa grafo.mmd.")
