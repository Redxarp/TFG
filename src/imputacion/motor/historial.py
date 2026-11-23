"""Aprendizaje a partir de imputaciones ya validadas por el abogado.

Cada vez que el abogado acepta o corrige un bloque, sabemos a qué expediente
pertenecían los eventos de ese bloque. Con eso el sistema aprende asociaciones
que no están en la ficha del expediente: qué compañeros trabajan en qué asuntos,
qué documentos pertenecen a cada expediente, cómo se titulan sus correos...
"""

from __future__ import annotations

from collections import Counter, defaultdict

from imputacion.modelos import Evento, Evidencia
from imputacion.motor.semantico import texto_evento
from imputacion.motor.texto import nombre_fichero, normalizar


class Historial:
    def __init__(self, min_apariciones: int = 2):
        self.min_apariciones = min_apariciones
        self.participantes: dict[str, Counter] = defaultdict(Counter)
        self.ficheros: dict[str, Counter] = defaultdict(Counter)
        self.titulos: dict[str, Counter] = defaultdict(Counter)
        self.textos: dict[str, list[str]] = defaultdict(list)
        self.n_validados = 0

    def aprender(self, eventos: list[Evento], etiquetas: dict[str, str]) -> "Historial":
        """``etiquetas``: id de evento -> expediente validado (el del bloque)."""
        for ev in eventos:
            exp = etiquetas.get(ev.id)
            if not exp:
                continue
            self.n_validados += 1
            for p in ev.participantes:
                self.participantes[p.lower()][exp] += 1
            if ev.ruta:
                self.ficheros[nombre_fichero(ev.ruta).lower()][exp] += 1
            self.titulos[normalizar(ev.titulo)][exp] += 1
            if ev.tipo != "generico":
                self.textos[exp].append(texto_evento(ev))
        return self

    def _evidencia(self, conteo: Counter, peso_max: float, plantilla: str) -> list[Evidencia]:
        total = sum(conteo.values())
        if total < self.min_apariciones:
            return []
        out = []
        for exp, n in conteo.most_common(2):
            cuota = n / total
            if cuota >= 0.6:
                out.append(Evidencia(exp, round(peso_max * cuota, 3), plantilla.format(n=n, total=total), "historial"))
        return out

    def evidencias(self, ev: Evento) -> list[Evidencia]:
        out: list[Evidencia] = []
        for p in ev.participantes:
            c = self.participantes.get(p.lower())
            if c:
                out += self._evidencia(c, 0.6, f"Historial: {p} aparece en {{n}} de {{total}} actividades validadas de este expediente")
        if ev.ruta:
            c = self.ficheros.get(nombre_fichero(ev.ruta).lower())
            if c:
                out += self._evidencia(c, 0.85, "Historial: este archivo se imputó aquí {n} de {total} veces")
        if ev.tipo != "generico":
            c = self.titulos.get(normalizar(ev.titulo))
            if c:
                out += self._evidencia(c, 0.5, "Historial: título visto {n} de {total} veces en este expediente")
        return out
