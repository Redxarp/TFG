"""Capa 3 (opcional): un LLM revisa los bloques dudosos.

Solo se llama al LLM para los bloques con confianza baja, así el coste y la
exposición de datos son mínimos. Antes de enviar nada se **seudonimizan** las
direcciones de correo (se conserva el dominio, que es una señal útil, pero no
la persona).

Proveedores soportados:

* ``anthropic``: API de Claude (variable ``ANTHROPIC_API_KEY``).
* ``openai``: cualquier API compatible con OpenAI. Sirve para Azure OpenAI y
  para modelos locales con Ollama (``OPENAI_BASE_URL=http://localhost:11434/v1``),
  que es la opción que mejor encaja con la confidencialidad de un despacho.

Con datos sintéticos se puede usar cualquiera; con datos reales de Vento solo
uno desplegado en su propio entorno (local o en su tenant de Azure).
"""

from __future__ import annotations

import hashlib
import json
import os
import re
from dataclasses import replace
from typing import Protocol

from imputacion.modelos import BloquePropuesto, Evento, Expediente

RE_EMAIL = re.compile(r"\b([A-Za-z0-9._%+-]+)@([A-Za-z0-9.-]+\.[A-Za-z]{2,})\b")

SISTEMA = """Eres un asistente de imputación de horas de un despacho de abogados.
Recibes un bloque de actividad digital de un abogado y la lista de expedientes
abiertos. Decide a qué expediente corresponde el bloque.
Responde SOLO con JSON: {"expediente": "<id o null>", "confianza": <0..1>,
"explicacion": "<una frase>", "descripcion": "<descripción facturable breve, en español>"}.
Si no hay información suficiente, usa expediente null y confianza baja. No inventes."""


class ClienteLLM(Protocol):
    def completar(self, sistema: str, mensaje: str) -> str: ...


class ClienteAnthropic:
    def __init__(self, modelo: str | None = None):
        import anthropic  # dependencia opcional

        self.cliente = anthropic.Anthropic()
        self.modelo = modelo or os.getenv("IMPUTACION_LLM_MODELO", "claude-haiku-5-5")

    def completar(self, sistema: str, mensaje: str) -> str:
        r = self.cliente.messages.create(
            model=self.modelo, max_tokens=400, system=sistema,
            messages=[{"role": "user", "content": mensaje}],
        )
        return r.content[0].text


class ClienteOpenAICompatible:
    def __init__(self, modelo: str | None = None):
        from openai import OpenAI  # dependencia opcional

        self.cliente = OpenAI(api_key=os.getenv("OPENAI_API_KEY", "ollama"))  # usa OPENAI_BASE_URL si existe
        self.modelo = modelo or os.getenv("IMPUTACION_LLM_MODELO", "llama3.1:8b")

    def completar(self, sistema: str, mensaje: str) -> str:
        r = self.cliente.chat.completions.create(
            model=self.modelo, temperature=0,
            messages=[{"role": "system", "content": sistema}, {"role": "user", "content": mensaje}],
        )
        return r.choices[0].message.content or ""


def crear_cliente(proveedor: str) -> ClienteLLM:
    if proveedor == "anthropic":
        return ClienteAnthropic()
    if proveedor == "openai":
        return ClienteOpenAICompatible()
    raise ValueError(f"Proveedor LLM desconocido: {proveedor}")


def seudonimizar(texto: str) -> str:
    def _sustituir(m: re.Match) -> str:
        h = hashlib.sha256(m.group(1).lower().encode()).hexdigest()[:6]
        return f"persona_{h}@{m.group(2)}"

    return RE_EMAIL.sub(_sustituir, texto)


def construir_mensaje(bloque: BloquePropuesto, eventos: list[Evento], expedientes: list[Expediente]) -> str:
    lineas = ["EXPEDIENTES ABIERTOS:"]
    for e in expedientes:
        lineas.append(f"- {e.id} | {e.cliente} | {e.asunto} | claves: {', '.join(e.palabras_clave)}")
    lineas.append("\nPROPUESTA ACTUAL DEL SISTEMA: " + json.dumps({"alternativas": bloque.alternativas}))
    lineas.append(f"\nBLOQUE {bloque.inicio:%Y-%m-%d %H:%M}-{bloque.fin:%H:%M}:")
    for ev in eventos:
        partes = f" con {', '.join(ev.participantes)}" if ev.participantes else ""
        ruta = f" [{ev.ruta}]" if ev.ruta else ""
        lineas.append(f"- {ev.inicio:%H:%M}-{ev.fin:%H:%M} {ev.tipo}: {ev.titulo}{ruta}{partes}")
    return seudonimizar("\n".join(lineas))


def interpretar(respuesta: str, ids_validos: set[str]) -> dict | None:
    m = re.search(r"\{.*\}", respuesta, flags=re.DOTALL)
    if not m:
        return None
    try:
        datos = json.loads(m.group(0))
    except json.JSONDecodeError:
        return None
    exp = datos.get("expediente")
    if exp is not None and exp not in ids_validos:
        return None  # el LLM ha inventado un expediente: se descarta
    try:
        conf = max(0.0, min(1.0, float(datos.get("confianza", 0))))
    except (TypeError, ValueError):
        conf = 0.0
    return {"expediente": exp, "confianza": conf, "explicacion": str(datos.get("explicacion", "")),
            "descripcion": str(datos.get("descripcion", ""))}


def refinar(bloques: list[BloquePropuesto], eventos: list[Evento], expedientes: list[Expediente],
            cliente: ClienteLLM, umbral: float = 0.6) -> list[BloquePropuesto]:
    """Pasa por el LLM los bloques con confianza < ``umbral``."""
    por_id = {e.id: e for e in eventos}
    ids = {e.id for e in expedientes}
    salida = []
    for b in bloques:
        if b.confianza >= umbral:
            salida.append(b)
            continue
        try:
            r = interpretar(cliente.completar(SISTEMA, construir_mensaje(b, [por_id[i] for i in b.eventos], expedientes)), ids)
        except Exception as exc:  # red, cuota, etc.: nunca romper el flujo
            r = None
            b = replace(b, explicacion=b.explicacion + [f"LLM no disponible: {type(exc).__name__}"])
        if r is None:
            salida.append(b)
            continue
        salida.append(replace(
            b,
            expediente=r["expediente"],
            confianza=round(r["confianza"], 3),
            explicacion=[f"LLM: {r['explicacion']}"] + b.explicacion,
            descripcion=r["descripcion"] or b.descripcion,
            estado="propuesto" if r["expediente"] and r["confianza"] >= umbral else ("revisar" if r["expediente"] else "sin_evidencia"),
            fuente="llm",
        ))
    return salida
