"""Métricas para medir la calidad de las propuestas frente a la verdad de referencia.

Se mide a nivel de **minuto** (lo que importa para facturar) y a nivel de
**bloque** (lo que ve y valida el abogado):

* ``cobertura``: % de minutos trabajados que el sistema llega a proponer.
* ``precision_minutos``: de los minutos propuestos, % imputados al expediente correcto.
* ``exactitud_global``: minutos correctos / minutos trabajados (cobertura × precisión).
* ``acierto_bloques`` y ``acierto_top3``: % de bloques cuyo expediente (o alguna de
  sus 3 alternativas) coincide con el mayoritario real.
* ``curva_confianza``: precisión y cobertura si solo se auto-aceptan los bloques
  con confianza ≥ umbral. Sirve para elegir el umbral de «revisar».
* ``por_dificultad``: acierto por evento según la dificultad anotada.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from datetime import datetime, timedelta

from imputacion.modelos import BloqueGold, BloquePropuesto, Evento

PASO = timedelta(minutes=1)


def _minutos(inicio: datetime, fin: datetime):
    t = inicio.replace(second=0, microsecond=0)
    while t < fin:
        yield t
        t += PASO


def mapa_gold(bloques: list[BloqueGold]) -> dict[datetime, tuple[str, bool]]:
    m = {}
    for b in bloques:
        for t in _minutos(b.inicio, b.fin):
            m[t] = (b.expediente, b.sin_rastro)
    return m


def mapa_propuesto(bloques: list[BloquePropuesto]) -> dict[datetime, BloquePropuesto]:
    m = {}
    for b in bloques:
        for t in _minutos(b.inicio, b.fin):
            m[t] = b
    return m


def evaluar(propuestas: list[BloquePropuesto], gold: list[BloqueGold], eventos: list[Evento] | None = None,
            facturables: set[str] | None = None) -> dict:
    mg = mapa_gold(gold)
    mp = mapa_propuesto(propuestas)
    trabajados = len(mg)
    con_rastro = sum(1 for _, sr in mg.values() if not sr)

    propuestos = [t for t in mg if t in mp and mp[t].expediente]
    correctos = [t for t in propuestos if mp[t].expediente == mg[t][0]]

    # Nivel de bloque: expediente mayoritario real en los minutos del bloque.
    aciertos = top3 = evaluables = 0
    errores = []
    confusiones: Counter = Counter()
    for b in propuestas:
        reales = Counter(mg[t][0] for t in _minutos(b.inicio, b.fin) if t in mg)
        if not reales or b.expediente is None:
            continue
        real = reales.most_common(1)[0][0]
        evaluables += 1
        if b.expediente == real:
            aciertos += 1
        else:
            confusiones[(real, b.expediente)] += 1
            errores.append({"bloque": b.id, "inicio": b.inicio.isoformat(timespec="minutes"), "minutos": round(b.minutos),
                            "real": real, "propuesto": b.expediente, "confianza": b.confianza,
                            "explicacion": b.explicacion})
        if real in [a for a, _ in b.alternativas[:3]]:
            top3 += 1

    # Curva confianza -> precisión / cobertura (ponderada por minutos).
    curva = []
    for umbral in [0.0, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9]:
        acept = [t for t in propuestos if mp[t].confianza >= umbral]
        ok = sum(1 for t in acept if mp[t].expediente == mg[t][0])
        curva.append({"umbral": umbral, "cobertura": _pct(len(acept), trabajados),
                      "precision": _pct(ok, len(acept))})

    resultado = {
        "minutos_trabajados": trabajados,
        "minutos_con_rastro_digital": con_rastro,
        "cobertura": _pct(len(propuestos), trabajados),
        "precision_minutos": _pct(len(correctos), len(propuestos)),
        "exactitud_global": _pct(len(correctos), trabajados),
        "techo_por_falta_de_rastro": _pct(con_rastro, trabajados),
        "bloques_propuestos": len(propuestas),
        "bloques_gold": len(gold),
        "acierto_bloques": _pct(aciertos, evaluables),
        "acierto_top3": _pct(top3, evaluables),
        "bloques_a_revisar": sum(1 for b in propuestas if b.estado != "propuesto"),
        "curva_confianza": curva,
        "confusiones": [{"real": r, "propuesto": p, "veces": n} for (r, p), n in confusiones.most_common(8)],
        "errores": sorted(errores, key=lambda e: -e["minutos"])[:15],
    }

    if facturables is not None:
        # ¿Se ha propuesto como facturable tiempo que no lo era (o al revés)?
        fact_mal = sum(1 for t in propuestos if (mp[t].expediente in facturables) != (mg[t][0] in facturables))
        resultado["error_facturable_minutos"] = fact_mal

    if eventos is not None:
        por_dif: dict[str, list[int]] = defaultdict(lambda: [0, 0])
        bloque_de_evento = {e: b for b in propuestas for e in b.eventos}
        gold_bloque = {b.id: b.expediente for b in gold}
        for ev in eventos:
            b = bloque_de_evento.get(ev.id)
            if b is None or ev.dificultad is None:
                continue
            real = gold_bloque.get(ev.gold_bloque, ev.gold_expediente)
            por_dif[ev.dificultad][1] += 1
            por_dif[ev.dificultad][0] += int(b.expediente == real)
        resultado["por_dificultad"] = {k: {"acierto": _pct(ok, n), "eventos": n} for k, (ok, n) in sorted(por_dif.items())}
    return resultado


def _pct(a: float, b: float) -> float:
    return round(100 * a / b, 1) if b else 0.0


def analisis_llm(base: list[BloquePropuesto], con_llm: list[BloquePropuesto], gold: list[BloqueGold]) -> dict:
    """Qué cambió el LLM respecto al motor y si su confianza declarada sirve de algo."""
    mg = mapa_gold(gold)

    def real(b):
        c = Counter(mg[t][0] for t in _minutos(b.inicio, b.fin) if t in mg)
        return c.most_common(1)[0][0] if c else None

    por_id = {b.id: b for b in base}
    cambios, calibracion = [], defaultdict(lambda: [0, 0])
    for b in con_llm:
        if b.fuente != "llm":
            continue
        r, m = real(b), por_id.get(b.id)
        if m is not None and m.expediente != b.expediente:
            cambios.append({"bloque": b.id, "inicio": b.inicio.isoformat(timespec="minutes"), "minutos": round(b.minutos),
                            "real": r, "motor": m.expediente, "llm": b.expediente,
                            "efecto": "arregla" if b.expediente == r else ("estropea" if m.expediente == r else "sigue mal")})
        clave = "sin respuesta válida" if b.expediente is None else f"{b.confianza:.2f}"
        calibracion[clave][1] += 1
        calibracion[clave][0] += int(b.expediente is not None and b.expediente == r)
    return {"cambios": cambios,
            "calibracion": {k: {"aciertos": ok, "bloques": n} for k, (ok, n) in sorted(calibracion.items())}}
