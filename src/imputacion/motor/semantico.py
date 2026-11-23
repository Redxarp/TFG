"""Capa 2: similitud semántica entre la actividad y la ficha de cada expediente.

En la PoC se usa TF-IDF con n-gramas de caracteres: funciona sin descargar
modelos, es robusto a tildes, mayúsculas y nombres de archivo pegados
(«RiasAltas»), y es fácil de explicar. El diseño permite sustituirlo por
embeddings neuronales (``sentence-transformers``) sin tocar el resto del motor.
"""

from __future__ import annotations

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.pipeline import FeatureUnion

from imputacion.modelos import Evento, Evidencia, Expediente
from imputacion.motor.texto import limpiar_titulo, nombre_fichero, normalizar

UMBRAL_MINIMO = 0.10  # por debajo, no se considera evidencia
PALABRAS_VACIAS = "de la el en y a con por para del los las un una contra sobre al lo re".split()
PESO_MAXIMO = 0.7  # la similitud nunca pesa tanto como una regla dura


def texto_evento(ev: Evento) -> str:
    return f"{limpiar_titulo(ev.titulo)} {normalizar(nombre_fichero(ev.ruta))}".strip()


class SimilitudSemantica:
    def __init__(self, expedientes: list[Expediente], textos_extra: dict[str, list[str]] | None = None):
        """``textos_extra``: textos de actividad ya validada por el abogado para
        cada expediente (aprendizaje a partir de su historial)."""
        self.ids = [e.id for e in expedientes]
        perfiles = []
        for e in expedientes:
            texto = normalizar(e.texto_perfil())
            if textos_extra and textos_extra.get(e.id):
                texto += " " + " ".join(textos_extra[e.id])
            perfiles.append(texto)
        # Unión de n-gramas de caracteres (robustos a «RiasAltas», tildes, plurales)
        # y de palabras (más precisos). Se promedian para quedar en [0, 1].
        self.vectorizador = FeatureUnion([
            ("caracteres", TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), sublinear_tf=True)),
            ("palabras", TfidfVectorizer(analyzer="word", stop_words=PALABRAS_VACIAS, sublinear_tf=True)),
        ])
        self.matriz = self.vectorizador.fit_transform(perfiles)
        self.nombres = {e.id: e.cliente for e in expedientes}

    def similitudes(self, texto: str) -> np.ndarray:
        if not texto.strip():
            return np.zeros(len(self.ids))
        v = self.vectorizador.transform([texto])
        return (self.matriz @ v.T).toarray().ravel() / 2

    def evidencias(self, ev: Evento, top: int = 2) -> list[Evidencia]:
        texto = texto_evento(ev)
        sims = self.similitudes(texto)
        if sims.max() < UMBRAL_MINIMO:
            return []
        out = []
        for i in np.argsort(-sims)[:top]:
            s = float(sims[i])
            if s < UMBRAL_MINIMO or s < 0.6 * sims.max():
                continue
            peso = min(PESO_MAXIMO, s * 1.5)
            out.append(Evidencia(self.ids[i], round(peso, 3),
                                 f"Texto similar a la ficha del expediente (similitud {s:.2f})", "semantico"))
        return out
