"""Generación (sin LLM) de la descripción facturable de un bloque."""

from __future__ import annotations

from collections import defaultdict

from imputacion.modelos import Evento, Expediente
from imputacion.motor.texto import fichero_legible, nombre_fichero

GENERICAS_DOC = ("Documento", "borrador", "Notas reunion")


def _frase(ev: Evento, exp: Expediente | None) -> str | None:
    if ev.tipo == "documento":
        nombre = fichero_legible(nombre_fichero(ev.ruta) or ev.titulo.split(" - ")[0])
        if nombre.startswith(GENERICAS_DOC):
            return "Redacción de documentación"
        return f"Redacción/revisión de «{nombre}»"
    if ev.tipo == "pdf":
        return f"Análisis de «{fichero_legible(nombre_fichero(ev.ruta) or ev.titulo.split(' - ')[0])}»"
    if ev.tipo in ("correo_enviado", "correo_recibido"):
        interlocutor = "el cliente" if exp and any(p.split("@")[-1] == exp.dominio_cliente or p in exp.contactos for p in ev.participantes) else "el equipo"
        return f"Correspondencia con {interlocutor}"
    if ev.tipo == "navegador":
        consulta = ev.titulo.split(" - ")[0]
        return f"Investigación jurídica ({consulta})" if "Aranzadi" in ev.titulo else None
    if ev.tipo == "llamada":
        return "Llamada con el cliente" if exp and set(ev.participantes) & set(exp.contactos) else "Llamada"
    if ev.tipo == "reunion":
        return f"Reunión: {ev.titulo}"
    return None


def describir(eventos: list[Evento], exp: Expediente | None, max_frases: int = 3) -> str:
    minutos: dict[str, float] = defaultdict(float)
    for ev in eventos:
        f = _frase(ev, exp)
        if f:
            minutos[f] += ev.minutos
    if not minutos:
        return "Trabajo sin descripción identificable"
    frases = sorted(minutos, key=minutos.get, reverse=True)[:max_frases]
    return "; ".join(frases) + "."
