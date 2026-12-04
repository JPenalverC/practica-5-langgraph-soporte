# ============================================================
# HERRAMIENTAS DE SOPORTE (SOLO LECTURA)
# Trabajan sobre el archivo ficticio datos/soporte.json.
# Ninguna herramienta modifica datos ni ejecuta código.
# ============================================================

import json
import re
import unicodedata
from pathlib import Path

from langchain_core.tools import tool

RUTA_DATOS = Path(__file__).resolve().parent.parent / "datos" / "soporte.json"

# Formato válido de un ticket: TCK- seguido de 4 dígitos.
PATRON_TICKET = re.compile(r"TCK-\d{4}")

# Un tema de búsqueda solo admite letras, números, espacios y guiones.
PATRON_TEMA = re.compile(r"[a-z0-9 \-]+")
LONGITUD_MAXIMA_TEMA = 60


class ArgumentoInvalido(ValueError):
    """El modelo ha enviado un argumento que no supera la validación."""


def cargar_datos():
    """Lee los datos ficticios de soporte."""
    return json.loads(RUTA_DATOS.read_text(encoding="utf-8"))


def normalizar(texto):
    """Minúsculas, sin tildes y sin espacios sobrantes."""
    sin_tildes = unicodedata.normalize("NFKD", texto)
    sin_tildes = "".join(c for c in sin_tildes if not unicodedata.combining(c))
    return " ".join(sin_tildes.lower().split())


# 1. CONSULTAR EL ESTADO DE UN TICKET

@tool
def consultar_ticket(ticket_id: str) -> str:
    """Consulta el estado de un ticket de soporte.

    Usa esta herramienta cuando el usuario pregunte por un ticket.
    ticket_id debe tener el formato TCK-0000, por ejemplo TCK-1001.
    """

    # Validación del argumento antes de acceder a los datos.
    identificador = ticket_id.strip().upper()

    if not PATRON_TICKET.fullmatch(identificador):
        raise ArgumentoInvalido(
            f"'{ticket_id}' no es un identificador válido. "
            "El formato correcto es TCK-0000, por ejemplo TCK-1001."
        )

    ticket = cargar_datos()["tickets"].get(identificador)

    # Respuesta controlada cuando el ticket no existe.
    if ticket is None:
        return (
            f"No existe ningún ticket con el identificador {identificador}. "
            "Pide al usuario que revise el número."
        )

    return (
        f"Ticket {identificador}\n"
        f"Asunto: {ticket['asunto']}\n"
        f"Estado: {ticket['estado']}\n"
        f"Prioridad: {ticket['prioridad']}\n"
        f"Última actualización: {ticket['ultima_actualizacion']}\n"
        f"Nota: {ticket['nota']}"
    )


# 2. BUSCAR UN ARTÍCULO DE AYUDA

@tool
def buscar_articulo(tema: str) -> str:
    """Busca un artículo breve de ayuda en la base de conocimiento.

    Usa esta herramienta para dudas de uso o configuración, por ejemplo:
    contraseña, factura, vpn, correo o impresora.
    tema debe ser una o pocas palabras clave.
    """

    # Validación del argumento antes de buscar.
    consulta = normalizar(tema)

    if not consulta:
        raise ArgumentoInvalido("El tema de búsqueda está vacío.")

    if len(consulta) > LONGITUD_MAXIMA_TEMA:
        raise ArgumentoInvalido(
            f"El tema es demasiado largo (máximo {LONGITUD_MAXIMA_TEMA} caracteres). "
            "Usa una o pocas palabras clave."
        )

    if not PATRON_TEMA.fullmatch(consulta):
        raise ArgumentoInvalido(
            "El tema solo puede contener letras, números, espacios y guiones."
        )

    articulos = cargar_datos()["articulos"]
    palabras = set(consulta.split())

    # Buscamos el artículo cuyas palabras clave coinciden con la consulta.
    for articulo in articulos.values():
        if palabras & set(articulo["palabras_clave"]):
            return f"{articulo['titulo']}\n{articulo['ayuda']}"

    # Respuesta controlada cuando no hay ningún artículo.
    temas = ", ".join(articulos)
    return (
        f"No hay ningún artículo sobre '{tema.strip()}'. "
        f"Temas disponibles: {temas}."
    )


# Herramientas que el modelo puede solicitar.
HERRAMIENTAS = [consultar_ticket, buscar_articulo]
HERRAMIENTAS_POR_NOMBRE = {h.name: h for h in HERRAMIENTAS}
