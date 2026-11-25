"""Capa LLM: un modelo de lenguaje decide (y describe) bloques de actividad.

Dos formas de uso, que se comparan en el experimento:

* **refinar** (híbrido + LLM): solo se manda al LLM lo dudoso (confianza < umbral).
  Coste y exposición de datos mínimos.
* **solo LLM**: el LLM decide *todos* los bloques, sin ver lo que propone el motor.
  Sirve para responder a «¿por qué no se lo damos todo a un LLM?».

Antes de enviar nada se **seudonimizan** las direcciones de correo: se conserva
el dominio (es una pista útil) pero no la persona. El LLM solo puede elegir
entre expedientes existentes; si inventa uno o falla, se descarta su respuesta.

Proveedores:

* ``ollama``: modelo local en tu PC (http://localhost:11434). Gratis y nada sale
  del equipo: es la opción más parecida a lo que aceptaría Vento con datos reales.
* ``openai``: cualquier API compatible con OpenAI (OpenAI, Azure OpenAI, LM Studio...).
* ``anthropic``: API de Claude (variable ``ANTHROPIC_API_KEY``).
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import sys
import time
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Protocol

from imputacion.modelos import BloquePropuesto, Evento, Expediente

RE_EMAIL = re.compile(r"\b([A-Za-z0-9._%+-]+)@([A-Za-z0-9.-]+\.[A-Za-z]{2,})\b")
RE_PENSAMIENTO = re.compile(r"<think>.*?</think>", flags=re.DOTALL)  # modelos «razonadores» (qwen3, deepseek-r1)

MODELO_POR_DEFECTO = {"ollama": "qwen2.5:7b", "openai": "gpt-4o-mini", "anthropic": "claude-haiku-5-5"}

SISTEMA = """Eres un asistente de imputación de horas de un despacho de abogados español.
Recibes un bloque de actividad digital de un abogado y la lista de expedientes abiertos.
Decide a qué expediente corresponde el bloque. Fíjate en carpetas, referencias
(p. ej. 2026-0142), interlocutores, nombres de clientes y contrapartes y en el tema.
Los expedientes INT-* son tiempo interno no facturable.
Responde SOLO con un objeto JSON, sin texto adicional:
{"expediente": "<id exacto de la lista o null>", "confianza": <número entre 0 y 1>,
 "explicacion": "<una frase>", "descripcion": "<descripción facturable breve en español>"}
Si no hay información suficiente, usa "expediente": null y confianza baja. No inventes.
La confianza debe reflejar la evidencia real: si varios expedientes encajan igual de bien
(por ejemplo, un cliente con dos expedientes y ninguna pista más), elige el más probable
pero con confianza 0.5 o menor.
Los identificadores persona_xxxxxx son personas anonimizadas: en la descripción facturable
no los uses; habla de «el cliente», «la contraparte» o «el equipo»."""


# ------------------------------------------------------------------ clientes


class ClienteLLM(Protocol):
    modelo: str

    def completar(self, sistema: str, mensaje: str) -> str: ...


class ClienteAnthropic:
    def __init__(self, modelo: str | None = None):
        import anthropic  # dependencia opcional: pip install -e ".[llm]"

        self.cliente = anthropic.Anthropic()
        self.modelo = modelo or MODELO_POR_DEFECTO["anthropic"]

    def completar(self, sistema: str, mensaje: str) -> str:
        r = self.cliente.messages.create(model=self.modelo, max_tokens=400, temperature=0, system=sistema,
                                         messages=[{"role": "user", "content": mensaje}])
        return r.content[0].text


class ClienteOpenAICompatible:
    def __init__(self, modelo: str, url: str | None = None, clave: str | None = None, timeout: float = 300):
        from openai import OpenAI  # dependencia opcional: pip install -e ".[llm]"

        self.cliente = OpenAI(base_url=url, api_key=clave or os.getenv("OPENAI_API_KEY") or "sin-clave", timeout=timeout)
        self.modelo = modelo

    def completar(self, sistema: str, mensaje: str) -> str:
        r = self.cliente.chat.completions.create(
            model=self.modelo, temperature=0,
            messages=[{"role": "system", "content": sistema}, {"role": "user", "content": mensaje}],
        )
        return r.choices[0].message.content or ""


def crear_cliente(proveedor: str, modelo: str | None = None, url: str | None = None) -> ClienteLLM:
    modelo = modelo or os.getenv("IMPUTACION_LLM_MODELO") or MODELO_POR_DEFECTO.get(proveedor)
    if proveedor == "ollama":
        return ClienteOpenAICompatible(modelo, url or "http://localhost:11434/v1", clave="ollama")
    if proveedor == "openai":
        return ClienteOpenAICompatible(modelo, url or os.getenv("OPENAI_BASE_URL"))
    if proveedor == "anthropic":
        return ClienteAnthropic(modelo)
    raise ValueError(f"Proveedor LLM desconocido: {proveedor}")


@dataclass
class ClienteMedido:
    """Envuelve un cliente: mide tiempos y guarda las respuestas en caché (para no
    repetir llamadas lentas si se vuelve a lanzar el experimento)."""

    cliente: ClienteLLM
    cache: Path | None = None
    llamadas: int = 0
    desde_cache: int = 0
    errores: int = 0
    segundos: list[float] = field(default_factory=list)
    _memoria: dict[str, str] = field(default_factory=dict)

    def __post_init__(self):
        self.modelo = self.cliente.modelo
        if self.cache and self.cache.exists():
            for linea in self.cache.read_text(encoding="utf-8").splitlines():
                d = json.loads(linea)
                self._memoria[d["clave"]] = d["respuesta"]

    def completar(self, sistema: str, mensaje: str) -> str:
        clave = hashlib.sha256(f"{self.modelo}\n{sistema}\n{mensaje}".encode()).hexdigest()
        if clave in self._memoria:
            self.desde_cache += 1
            return self._memoria[clave]
        t0 = time.perf_counter()
        try:
            respuesta = self.cliente.completar(sistema, mensaje)
        except Exception:
            self.errores += 1
            raise
        finally:
            self.llamadas += 1
        self.segundos.append(time.perf_counter() - t0)
        self._memoria[clave] = respuesta
        if self.cache:
            self.cache.parent.mkdir(parents=True, exist_ok=True)
            with open(self.cache, "a", encoding="utf-8") as f:
                f.write(json.dumps({"clave": clave, "respuesta": respuesta}, ensure_ascii=False) + "\n")
        return respuesta

    def resumen(self) -> dict:
        s = self.segundos
        return {"modelo": self.modelo, "llamadas": self.llamadas, "desde_cache": self.desde_cache,
                "errores": self.errores, "segundos_media": round(sum(s) / len(s), 2) if s else None,
                "segundos_total": round(sum(s), 1)}


# ------------------------------------------------------------------ mensajes


def _alias_persona(usuario: str) -> str:
    return "persona_" + hashlib.sha256(usuario.lower().encode()).hexdigest()[:6]


def seudonimizar(texto: str) -> str:
    """Sustituye las personas por alias estables. Conserva el dominio del correo.

    Además del correo completo, se reemplaza la parte del usuario cuando aparece
    suelta (p. ej. «Llamada de Teams con jfernandez»). Las cuentas genéricas
    (rrhh@, administracion@...) se tratan igual: no aportan nada al LLM.
    """
    usuarios = {m.group(1) for m in RE_EMAIL.finditer(texto)}
    texto = RE_EMAIL.sub(lambda m: f"{_alias_persona(m.group(1))}@{m.group(2)}", texto)
    for u in sorted(usuarios, key=len, reverse=True):
        if len(u) >= 3:
            texto = re.sub(rf"(?<![\w.@-]){re.escape(u)}(?![\w@-])", _alias_persona(u), texto, flags=re.IGNORECASE)
    return texto


def construir_mensaje(bloque: BloquePropuesto, eventos: list[Evento], expedientes: list[Expediente],
                      incluir_propuesta: bool = True) -> str:
    lineas = ["EXPEDIENTES ABIERTOS:"]
    for e in expedientes:
        extra = f" | contraparte: {e.contraparte}" if e.contraparte else ""
        lineas.append(f"- {e.id} | {e.cliente} | {e.asunto}{extra} | claves: {', '.join(e.palabras_clave)}")
    if incluir_propuesta:
        lineas.append("\nPROPUESTA ACTUAL DEL SISTEMA (puede estar equivocada): " + json.dumps({"alternativas": bloque.alternativas}))
    lineas.append(f"\nBLOQUE {bloque.inicio:%Y-%m-%d %H:%M}-{bloque.fin:%H:%M}:")
    for ev in eventos:
        partes = f" con {', '.join(ev.participantes)}" if ev.participantes else ""
        ruta = f" [{ev.ruta}]" if ev.ruta else ""
        lineas.append(f"- {ev.inicio:%H:%M}-{ev.fin:%H:%M} {ev.tipo}: {ev.titulo}{ruta}{partes}")
    return seudonimizar("\n".join(lineas))


def normalizar_id(exp: str, ids_validos: set[str]) -> str | None:
    """Acepta variantes de formato de un id existente («2026-0133», «exp-2026-0133»),
    pero nunca un expediente que no exista."""
    if exp in ids_validos:
        return exp
    por_mayus = {i.upper(): i for i in ids_validos}
    if exp.strip().upper() in por_mayus:
        return por_mayus[exp.strip().upper()]
    m = re.search(r"(20\d{2})[-/ ](\d{4})", exp)
    if m:
        candidato = f"EXP-{m.group(1)}-{m.group(2)}"
        if candidato in ids_validos:
            return candidato
    return None


def interpretar(respuesta: str, ids_validos: set[str]) -> dict | None:
    respuesta = RE_PENSAMIENTO.sub("", respuesta)
    m = re.search(r"\{.*\}", respuesta, flags=re.DOTALL)
    if not m:
        return None
    try:
        datos = json.loads(m.group(0))
    except json.JSONDecodeError:
        return None
    if not isinstance(datos, dict):
        return None
    exp = datos.get("expediente")
    if exp in ("null", "", "None"):
        exp = None
    if exp is not None:
        exp = normalizar_id(str(exp), ids_validos)
        if exp is None:
            return None  # el LLM ha inventado un expediente: se descarta
    try:
        conf = max(0.0, min(1.0, float(datos.get("confianza", 0))))
    except (TypeError, ValueError):
        conf = 0.0
    return {"expediente": exp, "confianza": conf, "explicacion": str(datos.get("explicacion", "")),
            "descripcion": str(datos.get("descripcion", ""))}


def restaurar(texto: str, eventos: list[Evento]) -> str:
    """Deshace la seudonimización en local (el LLM nunca ve los nombres reales)."""
    for ev in eventos:
        for p in ev.participantes:
            usuario = p.split("@")[0]
            texto = texto.replace(_alias_persona(usuario), usuario)
    return texto


def _preguntar(cliente, bloque, eventos, expedientes, incluir_propuesta) -> tuple[dict | None, str | None]:
    try:
        texto = cliente.completar(SISTEMA, construir_mensaje(bloque, eventos, expedientes, incluir_propuesta))
    except Exception as exc:  # red, cuota, modelo no descargado...: nunca romper el flujo
        return None, f"LLM no disponible: {type(exc).__name__}: {str(exc)[:120]}"
    r = interpretar(texto, {e.id for e in expedientes})
    if r:
        r["explicacion"] = restaurar(r["explicacion"], eventos)
        r["descripcion"] = restaurar(r["descripcion"], eventos)
    return r, None if r else "Respuesta del LLM no válida (se descarta)"


def _progreso(i: int, n: int) -> None:
    print(f"\r  LLM: bloque {i}/{n}", end="", file=sys.stderr, flush=True)
    if i == n:
        print(file=sys.stderr)


# ------------------------------------------------------------------ modos


def refinar(bloques: list[BloquePropuesto], eventos: list[Evento], expedientes: list[Expediente],
            cliente: ClienteLLM, umbral: float = 0.6, max_bloques: int | None = None) -> list[BloquePropuesto]:
    """Híbrido + LLM: el LLM revisa solo los bloques con confianza < ``umbral``."""
    por_id = {e.id: e for e in eventos}
    dudosos = [b.id for b in bloques if b.confianza < umbral][:max_bloques]
    salida, hechos = [], 0
    for b in bloques:
        if b.id not in dudosos:
            salida.append(b)
            continue
        hechos += 1
        _progreso(hechos, len(dudosos))
        r, aviso = _preguntar(cliente, b, [por_id[i] for i in b.eventos], expedientes, incluir_propuesta=True)
        if r is None:
            salida.append(replace(b, explicacion=b.explicacion + [aviso]))
            continue
        if r["expediente"] is None:
            # El LLM puede cambiar una propuesta, pero no borrarla: si no lo ve claro,
            # se mantiene la del motor y el bloque sigue pendiente de revisar.
            salida.append(replace(b, explicacion=b.explicacion + [f"LLM: sin información suficiente ({r['explicacion']})"]))
            continue
        salida.append(replace(
            b,
            expediente=r["expediente"],
            confianza=round(r["confianza"], 3),
            alternativas=b.alternativas if r["expediente"] is None else
            [(r["expediente"], round(r["confianza"], 3))] + [a for a in b.alternativas if a[0] != r["expediente"]][:2],
            explicacion=[f"LLM: {r['explicacion']}"] + b.explicacion,
            descripcion=r["descripcion"] or b.descripcion,
            estado="propuesto" if r["confianza"] >= umbral else "revisar",
            fuente="llm",
        ))
    return salida


def solo_llm(bloques: list[BloquePropuesto], eventos: list[Evento], expedientes: list[Expediente],
             cliente: ClienteLLM, umbral: float = 0.6, max_bloques: int | None = None) -> list[BloquePropuesto]:
    """Solo LLM: decide todos los bloques sin ver la propuesta del motor.

    Usa los mismos límites de bloque que el motor para que la comparación sea
    justa (aquí se mide *decidir el expediente*, no segmentar).
    """
    por_id = {e.id: e for e in eventos}
    seleccion = bloques[:max_bloques]
    salida = []
    for i, b in enumerate(seleccion, 1):
        _progreso(i, len(seleccion))
        r, aviso = _preguntar(cliente, b, [por_id[x] for x in b.eventos], expedientes, incluir_propuesta=False)
        if r is None or r["expediente"] is None:
            salida.append(replace(b, expediente=None, confianza=0.0, alternativas=[], estado="sin_evidencia", fuente="llm",
                                  explicacion=[aviso or f"LLM: {r['explicacion']}"]))
            continue
        salida.append(replace(
            b, expediente=r["expediente"], confianza=round(r["confianza"], 3),
            alternativas=[(r["expediente"], round(r["confianza"], 3))],
            explicacion=[f"LLM: {r['explicacion']}"], descripcion=r["descripcion"] or b.descripcion,
            estado="propuesto" if r["confianza"] >= umbral else "revisar", fuente="llm",
        ))
    return salida
