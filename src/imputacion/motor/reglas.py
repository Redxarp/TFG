"""Capa 1: reglas deterministas.

Son baratas, rápidas y totalmente explicables. Cubren las señales «duras»:
número de expediente, carpeta del expediente, contactos y dominios del cliente,
compañeros asignados, nombres del cliente o de la contraparte y palabras clave.
"""

from __future__ import annotations

import re
from collections import defaultdict

from imputacion.modelos import Evento, Evidencia, Expediente
from imputacion.motor.texto import compactar, normalizar

RE_REFERENCIA = re.compile(r"(?<!\d)(20\d{2})[-/ ](\d{4})(?!\d)")
GENERICAS = {"grupo", "inversiones", "distribuciones", "tecnologias", "cooperativa", "hermanos",
             "administracion", "autonomica", "interno", "conservas"}


class ReglasExpedientes:
    def __init__(self, expedientes: list[Expediente], dominio_despacho: str = "vento.example"):
        self.expedientes = {e.id: e for e in expedientes}
        self.dominio_despacho = dominio_despacho
        # El nombre del propio despacho aparece en todas partes (p. ej. «asouto@vento.example»
        # en la bandeja de entrada), así que nunca puede servir como alias de un cliente.
        self.nombre_despacho = dominio_despacho.split(".")[0].lower()
        self.por_referencia = {e.id.split("-", 1)[-1]: e.id for e in expedientes if e.id.startswith("EXP-")}
        self.por_carpeta = {normalizar(e.carpeta): e.id for e in expedientes if e.carpeta}
        self.por_contacto: dict[str, set[str]] = defaultdict(set)
        self.por_dominio: dict[str, set[str]] = defaultdict(set)
        self.por_companero: dict[str, set[str]] = defaultdict(set)
        self.alias: dict[str, tuple[str, str]] = {}  # alias compacto -> (expediente, texto original)
        self.claves: dict[str, list[tuple[re.Pattern, str]]] = {}
        for e in expedientes:
            for c in e.contactos:
                self.por_contacto[c.lower()].add(e.id)
            if e.dominio_cliente:
                self.por_dominio[e.dominio_cliente.lower()].add(e.id)
            for c in e.equipo:
                self.por_companero[c.lower()].add(e.id)
            for nombre in filter(None, [e.cliente, e.contraparte]):
                for a in self._alias(nombre):
                    if self.nombre_despacho not in a:
                        self.alias.setdefault(a, (e.id, nombre))
            self.claves[e.id] = [
                (re.compile(rf"\b{re.escape(normalizar(k))}\b"), k) for k in e.palabras_clave
            ]
        # Un alias compartido por varios expedientes no discrimina: se descarta.
        conteo: dict[str, set[str]] = defaultdict(set)
        for e in expedientes:
            for nombre in filter(None, [e.cliente, e.contraparte]):
                for a in self._alias(nombre):
                    if self.nombre_despacho not in a:
                        conteo[a].add(e.id)
        self.alias_ambiguos = {a: ids for a, ids in conteo.items() if len(ids) > 1}

    @staticmethod
    def _alias(nombre: str) -> list[str]:
        palabras = [p for p in normalizar(nombre).split() if p not in {"s", "l", "a", "sl", "sa", "do", "de", "del"}]
        alias = {p for p in palabras if len(p) >= 5 and p not in GENERICAS}
        alias |= {a + b for a, b in zip(palabras, palabras[1:])}
        return sorted(alias)  # orden estable: el resultado no depende de PYTHONHASHSEED

    # ------------------------------------------------------------------ API

    def evidencias(self, ev: Evento) -> list[Evidencia]:
        out: list[Evidencia] = []
        texto_obs = f"{ev.titulo} {ev.ruta or ''}"
        norm = normalizar(texto_obs)

        # 1. Carpeta del expediente
        for carpeta, exp_id in self.por_carpeta.items():
            if carpeta in normalizar(ev.ruta or ""):
                out.append(Evidencia(exp_id, 0.97, f"Archivo guardado en la carpeta del expediente «{self.expedientes[exp_id].carpeta}»", "reglas"))
        # 2. Número de referencia en título o ruta
        if not out:
            for m in RE_REFERENCIA.finditer(texto_obs):
                exp_id = self.por_referencia.get(f"{m.group(1)}-{m.group(2)}")
                if exp_id:
                    out.append(Evidencia(exp_id, 0.95, f"Contiene la referencia {m.group(1)}-{m.group(2)}", "reglas"))

        # 3. Participantes: contactos, dominios y compañeros asignados
        for p in (x.lower() for x in ev.participantes):
            dominio = p.split("@")[-1]
            if p in self.por_contacto:
                ids = self.por_contacto[p]
                peso = 0.9 if len(ids) == 1 else 0.5
                for i in sorted(ids):
                    extra = "" if len(ids) == 1 else f" (comparte cliente con {len(ids) - 1} expediente/s más)"
                    out.append(Evidencia(i, peso, f"Interlocutor {p}, contacto de {self.expedientes[i].cliente}{extra}", "reglas"))
            elif dominio in self.por_dominio:
                ids = self.por_dominio[dominio]
                peso = 0.8 if len(ids) == 1 else 0.45
                for i in sorted(ids):
                    out.append(Evidencia(i, peso, f"Interlocutor del dominio @{dominio} ({self.expedientes[i].cliente})", "reglas"))
            elif p in self.por_companero:
                ids = self.por_companero[p]
                for i in sorted(ids):
                    out.append(Evidencia(i, 0.3 / len(ids), f"{p} está asignado al expediente", "reglas"))

        # 4. Nombre del cliente o de la contraparte en el título/archivo
        compacto = compactar(texto_obs)
        vistos = set()
        for alias, (exp_id, original) in self.alias.items():
            if alias in self.alias_ambiguos or exp_id in vistos:
                continue
            if alias in compacto:
                vistos.add(exp_id)
                out.append(Evidencia(exp_id, 0.65, f"Menciona a «{original}»", "reglas"))
        for alias, ids in sorted(self.alias_ambiguos.items()):
            if alias in compacto:
                for i in sorted(ids):
                    if i not in vistos:
                        vistos.add(i)
                        out.append(Evidencia(i, 0.35, f"Menciona a «{self.expedientes[i].cliente}» (cliente con varios expedientes)", "reglas"))

        # 5. Palabras clave del expediente
        for exp_id, patrones in self.claves.items():
            encontradas = [k for pat, k in patrones if pat.search(norm)]
            if encontradas:
                peso = min(0.55, 0.35 + 0.1 * (len(encontradas) - 1))
                out.append(Evidencia(exp_id, peso, "Palabras clave: " + ", ".join(f"«{k}»" for k in encontradas), "reglas"))
        return out
