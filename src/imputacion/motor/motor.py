"""Motor de imputación: de eventos sueltos a bloques propuestos con explicación.

Flujo:

1. **Puntuar** cada evento contra cada expediente combinando las evidencias de
   las capas activas (reglas, similitud semántica, historial) con un OR ruidoso:
   ``p = 1 - Π(1 - peso_i)``.
2. **Sesionizar**: cortar la línea temporal cuando hay huecos de inactividad o
   empieza una reunión.
3. **Segmentar** cada sesión: las interrupciones breves de otro asunto se
   absorben, los eventos sin información heredan el expediente de su contexto
   y los eventos consecutivos del mismo expediente se agrupan en un bloque.
4. **Agregar** cada bloque (puntuaciones ponderadas por minutos) para obtener
   el expediente propuesto, la confianza, las alternativas y la explicación.
5. (Opcional) **Refinar con un LLM** los bloques de baja confianza.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from datetime import timedelta

from imputacion.modelos import BloquePropuesto, Evento, Evidencia, Expediente
from imputacion.motor.descripcion import describir
from imputacion.motor.historial import Historial
from imputacion.motor.reglas import ReglasExpedientes
from imputacion.motor.semantico import SimilitudSemantica

MODOS = ("reglas", "semantico", "hibrido")
UMBRAL_INFORMATIVO = 0.3  # puntuación mínima para que un evento «diga algo»
MAX_HUECO = timedelta(minutes=10)  # hueco que corta una sesión
MAX_INTERRUPCION_MIN = 3  # interrupciones más cortas se absorben en el bloque
MIN_BLOQUE_MIN = 3
UMBRAL_FUERTE = 0.6  # evidencia suficiente para fijar el contexto
MARGEN_AMBIGUO = 0.2  # diferencia mínima entre los dos mejores candidatos
PESO_CONTEXTO = 0.4
MARGEN_SEGURO = 0.3  # por debajo, la confianza se reduce proporcionalmente


@dataclass
class EventoPuntuado:
    evento: Evento
    puntuaciones: dict[str, float]
    evidencias: list[Evidencia]
    absorbido: bool = False

    @property
    def fuerza(self) -> float:
        return max(self.puntuaciones.values(), default=0.0)

    @property
    def etiqueta(self) -> str | None:
        if self.fuerza < UMBRAL_INFORMATIVO:
            return None
        return _argmax(self.puntuaciones)


def _argmax(puntuaciones: dict[str, float]) -> str:
    """Máximo con desempate estable por id (los empates reales ya bajan la confianza)."""
    return min(puntuaciones, key=lambda k: (-round(puntuaciones[k], 9), k))


def combinar(evidencias: list[Evidencia]) -> dict[str, float]:
    resto: dict[str, float] = defaultdict(lambda: 1.0)
    for e in evidencias:
        resto[e.expediente] *= 1 - e.peso
    return {k: round(1 - v, 4) for k, v in resto.items()}


class MotorImputacion:
    def __init__(
        self,
        expedientes: list[Expediente],
        modo: str = "hibrido",
        historial: Historial | None = None,
        umbral_revision: float = 0.6,
        usar_contexto: bool = True,
        penalizar_empates: bool = True,
    ):
        if modo not in MODOS:
            raise ValueError(f"Modo desconocido: {modo}. Opciones: {MODOS}")
        self.expedientes = {e.id: e for e in expedientes}
        self.modo = modo
        self.historial = historial
        self.umbral_revision = umbral_revision
        self.usar_contexto = usar_contexto
        self.penalizar_empates = penalizar_empates
        self.reglas = ReglasExpedientes(expedientes) if modo in ("reglas", "hibrido") else None
        self.semantico = (
            SimilitudSemantica(expedientes, historial.textos if historial else None)
            if modo in ("semantico", "hibrido") else None
        )

    # ------------------------------------------------------------ 1. puntuar

    def puntuar(self, ev: Evento) -> EventoPuntuado:
        evidencias: list[Evidencia] = []
        if self.reglas:
            evidencias += self.reglas.evidencias(ev)
        if self.semantico:
            evidencias += self.semantico.evidencias(ev)
        if self.historial:
            evidencias += self.historial.evidencias(ev)
        return EventoPuntuado(ev, combinar(evidencias), evidencias)

    # ------------------------------------------------------------ 2-4. proponer

    def proponer(self, eventos: list[Evento]) -> list[BloquePropuesto]:
        puntuados = [self.puntuar(e) for e in sorted(eventos, key=lambda e: e.inicio)]
        grupos: list[list[EventoPuntuado]] = []
        for sesion in self._sesiones(puntuados):
            if self.usar_contexto:
                self._aplicar_contexto(sesion)
            grupos += self._segmentar(sesion)
        return [self._bloque(g, i + 1) for i, g in enumerate(grupos)]

    @staticmethod
    def _sesiones(eps: list[EventoPuntuado]) -> list[list[EventoPuntuado]]:
        sesiones: list[list[EventoPuntuado]] = []
        for ep in eps:
            nueva = (
                not sesiones
                or ep.evento.inicio - sesiones[-1][-1].evento.fin > MAX_HUECO
                or ep.evento.inicio.date() != sesiones[-1][-1].evento.inicio.date()
                or ep.evento.tipo == "reunion"
                or sesiones[-1][-1].evento.tipo == "reunion"
            )
            if nueva:
                sesiones.append([ep])
            else:
                sesiones[-1].append(ep)
        return sesiones

    def _aplicar_contexto(self, sesion: list[EventoPuntuado]) -> None:
        """Un evento con pistas débiles o empatadas probablemente sigue con lo que se
        estaba haciendo. Se añade una evidencia «de contexto» hacia el último expediente
        con evidencia fuerte de la sesión (sin contar interrupciones breves)."""
        contexto: str | None = None
        for ep in sesion:
            punt = sorted(ep.puntuaciones.values(), reverse=True)
            fuerza = punt[0] if punt else 0.0
            margen = fuerza - (punt[1] if len(punt) > 1 else 0.0)
            ambiguo = 0 < fuerza and (fuerza < UMBRAL_FUERTE or margen < MARGEN_AMBIGUO)
            if ambiguo and contexto and ep.evento.tipo != "generico":
                cliente = self.expedientes[contexto].cliente
                ep.evidencias.append(Evidencia(contexto, PESO_CONTEXTO,
                                               f"Contexto: continúa el trabajo de {cliente} de los minutos anteriores", "contexto"))
                ep.puntuaciones = combinar(ep.evidencias)
            elif not ambiguo and fuerza >= UMBRAL_FUERTE and ep.evento.minutos > MAX_INTERRUPCION_MIN:
                contexto = ep.etiqueta

    def _segmentar(self, sesion: list[EventoPuntuado]) -> list[list[EventoPuntuado]]:
        etiquetas = [ep.etiqueta for ep in sesion]
        n = len(sesion)

        # a) Interrupciones breves entre dos eventos del mismo expediente.
        for i, ep in enumerate(sesion):
            if etiquetas[i] is None or ep.evento.minutos > MAX_INTERRUPCION_MIN:
                continue
            ant = next((etiquetas[j] for j in range(i - 1, -1, -1) if etiquetas[j]), None)
            sig = next((etiquetas[j] for j in range(i + 1, n) if etiquetas[j]), None)
            if ant and ant == sig and ant != etiquetas[i]:
                etiquetas[i] = ant
                ep.absorbido = True

        # b) Eventos sin información heredan el contexto (anterior y, si no hay, posterior).
        ultimo = None
        for i in range(n):
            if etiquetas[i]:
                ultimo = etiquetas[i]
            elif ultimo:
                etiquetas[i] = ultimo
        siguiente = None
        for i in range(n - 1, -1, -1):
            if etiquetas[i]:
                siguiente = etiquetas[i]
            elif siguiente:
                etiquetas[i] = siguiente

        # c) Agrupar consecutivos con la misma etiqueta.
        grupos: list[list[EventoPuntuado]] = []
        previa = object()
        for ep, et in zip(sesion, etiquetas):
            if et != previa:
                grupos.append([])
                previa = et
            grupos[-1].append(ep)

        # d) Fusionar bloques diminutos con el anterior (o el siguiente).
        cambiado = True
        while cambiado and len(grupos) > 1:
            cambiado = False
            for i, g in enumerate(grupos):
                dur = (g[-1].evento.fin - g[0].evento.inicio).total_seconds() / 60
                if dur < MIN_BLOQUE_MIN:
                    destino = i - 1 if i > 0 else i + 1
                    if destino < i:
                        grupos[destino] = grupos[destino] + g
                    else:
                        grupos[destino] = g + grupos[destino]
                    del grupos[i]
                    cambiado = True
                    break
        # e) Tras fusionar, unir vecinos que hayan quedado con el mismo expediente.
        fusionados: list[list[EventoPuntuado]] = []
        for g in grupos:
            if fusionados and self._top(fusionados[-1]) == self._top(g):
                fusionados[-1] += g
            else:
                fusionados.append(g)
        return fusionados

    @staticmethod
    def _agregado(grupo: list[EventoPuntuado]) -> dict[str, float]:
        agg: dict[str, float] = defaultdict(float)
        for ep in grupo:
            peso_tiempo = max(ep.evento.minutos, 1.0)
            for exp, p in ep.puntuaciones.items():
                agg[exp] += peso_tiempo * p
        return agg

    def _top(self, grupo: list[EventoPuntuado]) -> str | None:
        agg = self._agregado(grupo)
        if not agg or max(ep.fuerza for ep in grupo) < UMBRAL_INFORMATIVO:
            return None
        return _argmax(agg)

    def _bloque(self, grupo: list[EventoPuntuado], n: int) -> BloquePropuesto:
        inicio, fin = grupo[0].evento.inicio, grupo[-1].evento.fin
        eventos = [ep.evento for ep in grupo]
        top = self._top(grupo)
        if top is None:
            return BloquePropuesto(
                id=f"p{n:04d}", inicio=inicio, fin=fin, expediente=None, confianza=0.0, alternativas=[],
                explicacion=["No hay señales que relacionen esta actividad con ningún expediente."],
                descripcion=describir(eventos, None), eventos=[e.id for e in eventos], estado="sin_evidencia",
            )
        agg = self._agregado(grupo)
        total = sum(agg.values())
        probs = sorted(((k, v / total) for k, v in agg.items()), key=lambda x: (-x[1], x[0]))
        p1 = probs[0][1]
        mejor_evidencia = max(ep.puntuaciones.get(top, 0.0) for ep in grupo)
        confianza = 0.5 * p1 + 0.5 * mejor_evidencia
        if self.penalizar_empates and len(probs) > 1:
            # Si el segundo candidato está cerca, el bloque no puede salir como seguro.
            confianza *= min(1.0, (p1 - probs[1][1]) / MARGEN_SEGURO)
        confianza = round(confianza, 3)
        return BloquePropuesto(
            id=f"p{n:04d}", inicio=inicio, fin=fin, expediente=top, confianza=confianza,
            alternativas=[(k, round(v, 3)) for k, v in probs[:3]],
            explicacion=self._explicar(grupo, top, probs),
            descripcion=describir(eventos, self.expedientes.get(top)), eventos=[e.id for e in eventos],
            estado="propuesto" if confianza >= self.umbral_revision else "revisar",
        )

    def _explicar(self, grupo: list[EventoPuntuado], top: str, probs: list[tuple[str, float]]) -> list[str]:
        motivos: dict[str, list[float]] = {}
        for ep in grupo:
            for ev in ep.evidencias:
                if ev.expediente == top:
                    peso, minutos = motivos.get(ev.motivo, [0.0, 0.0])
                    motivos[ev.motivo] = [max(peso, ev.peso), minutos + ep.evento.minutos]
        orden = sorted(motivos.items(), key=lambda kv: -kv[1][0] * kv[1][1])
        elegidos = [m for m, _ in orden[:3]]
        # Si el contexto ha desempatado algo, el abogado tiene que verlo siempre.
        elegidos += [m for m, _ in orden[3:] if m.startswith("Contexto")]
        lineas = [f"{m} ({int(round(motivos[m][1]))} min)" for m in elegidos]
        minutos_total = sum(ep.evento.minutos for ep in grupo)
        directos = sum(ep.evento.minutos for ep in grupo if ep.puntuaciones.get(top, 0) >= UMBRAL_INFORMATIVO)
        lineas.append(f"{int(round(directos))} de {int(round(minutos_total))} min con señales directas de este expediente")
        absorbidos = sum(1 for ep in grupo if ep.absorbido)
        if absorbidos:
            lineas.append(f"Incluye {absorbidos} interrupción/es breve/s de otros asuntos")
        if len(probs) > 1 and probs[1][1] > 0.3:
            lineas.append(f"Duda con {probs[1][0]} ({probs[1][1]:.0%} del peso)")
        return lineas
