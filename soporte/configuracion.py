# ============================================================
# CONFIGURACIÓN DEL MODELO
# El modelo se elige mediante la variable de entorno MODEL_ID.
# ============================================================

import os

from dotenv import load_dotenv
from langchain_ollama import ChatOllama

# Cargamos las variables del archivo .env (si existe).
# El archivo .env no se sube al repositorio.
load_dotenv()

# Modelo local gratuito con soporte de herramientas.
MODELO_POR_DEFECTO = "qwen2.5:7b"


def obtener_model_id():
    """Devuelve el modelo configurado en MODEL_ID o el modelo por defecto."""
    return os.getenv("MODEL_ID") or MODELO_POR_DEFECTO


def crear_modelo():
    """Crea el modelo de chat ejecutado localmente mediante Ollama."""
    return ChatOllama(
        model=obtener_model_id(),
        temperature=0,
        base_url=os.getenv("OLLAMA_BASE_URL") or None,
    )
