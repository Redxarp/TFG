"""Utilidades de normalización de texto."""

from __future__ import annotations

import re
import unicodedata

# Sufijos de aplicación que aparecen en los títulos de ventana y no aportan nada.
RUIDO_APPS = [
    "microsoft edge", "google chrome", "adobe acrobat", "aranzadi instituciones", "microsoft teams",
    "outlook", "word", "excel", "llamada de teams con",
]
SUFIJOS_LEGALES = {"s", "l", "sl", "sa", "slu", "s.l.", "s.a."}


def normalizar(texto: str) -> str:
    """Minúsculas, sin tildes, separadores unificados."""
    texto = unicodedata.normalize("NFKD", texto or "")
    texto = "".join(c for c in texto if not unicodedata.combining(c)).lower()
    texto = re.sub(r"[_\\/\-.@:|\[\]()]+", " ", texto)
    return re.sub(r"\s+", " ", texto).strip()


def compactar(texto: str) -> str:
    """Normaliza y elimina espacios: «Rías Altas» y «RiasAltas» quedan iguales."""
    return normalizar(texto).replace(" ", "")


def limpiar_titulo(texto: str) -> str:
    """Quita los nombres de aplicaciones del título de ventana."""
    t = normalizar(texto)
    for r in RUIDO_APPS:
        t = t.replace(r, " ")
    return re.sub(r"\s+", " ", t).strip()


def nombre_fichero(ruta: str | None) -> str:
    if not ruta:
        return ""
    return re.split(r"[\\/]", ruta)[-1]


def fichero_legible(nombre: str) -> str:
    """«Demanda_RiasAltas_Meseta_v3.docx» -> «Demanda RiasAltas Meseta»."""
    base = re.sub(r"\.[A-Za-z0-9]{2,4}$", "", nombre)
    base = re.sub(r"[_ ]v\d+$|[_ ]rev\d+$", "", base, flags=re.IGNORECASE)
    return base.replace("_", " ").strip()
