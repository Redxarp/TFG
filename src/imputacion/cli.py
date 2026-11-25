"""Línea de comandos de la PoC.

Ejemplos::

    imputacion generar                      # crea el dataset sintético en data/
    imputacion experimento                  # compara modos y escribe results/
    imputacion llm-prueba --llm ollama      # comprueba que el LLM responde (1 bloque)
    imputacion experimento --llm ollama     # añade los modos «hibrido+llm» y «solo-llm»
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
import tempfile
import time
from datetime import date, timedelta
from pathlib import Path

from imputacion.evaluacion import evaluar
from imputacion.modelos import cargar_bloques_gold, cargar_eventos, cargar_expedientes
from imputacion.motor.historial import Historial
from imputacion.motor.motor import MotorImputacion
from imputacion.sintetico.generador import Generador

METRICAS = ["cobertura", "precision_minutos", "exactitud_global", "acierto_bloques", "acierto_top3"]
INICIO = date(2026, 11, 2)


def _cargar(carpeta: Path):
    return (cargar_expedientes(carpeta / "expedientes.json"), cargar_eventos(carpeta / "eventos.jsonl"),
            cargar_bloques_gold(carpeta / "bloques_gold.json"))


def ejecutar_modos(carpeta: Path, corte: date, llm=None) -> tuple[dict, dict]:
    """Entrena el historial con los días anteriores a ``corte`` y evalúa los posteriores."""
    exps, eventos, gold = _cargar(carpeta)
    entreno = [e for e in eventos if e.inicio.date() < corte]
    prueba = [e for e in eventos if e.inicio.date() >= corte]
    gold_prueba = [b for b in gold if b.inicio.date() >= corte]
    exp_de_bloque = {b.id: b.expediente for b in gold}
    # El abogado valida bloques, así que cada evento hereda el expediente de su bloque.
    historial = Historial().aprender(entreno, {e.id: exp_de_bloque[e.gold_bloque] for e in entreno})
    facturables = {e.id for e in exps if e.facturable}

    modos = {
        "reglas": MotorImputacion(exps, "reglas"),
        "semantico": MotorImputacion(exps, "semantico"),
        "hibrido": MotorImputacion(exps, "hibrido"),
        "hibrido+historial": MotorImputacion(exps, "hibrido", historial),
    }
    resultados, propuestas = {}, {}
    for nombre, motor in modos.items():
        p = motor.proponer(prueba)
        propuestas[nombre] = p
        resultados[nombre] = evaluar(p, gold_prueba, prueba, facturables)
    if llm is not None:
        from imputacion.motor.llm import refinar, solo_llm

        print("Modo hibrido+llm (solo bloques dudosos):", file=sys.stderr)
        propuestas["hibrido+llm"] = refinar(propuestas["hibrido"], prueba, exps, llm)
        print("Modo solo-llm (todos los bloques):", file=sys.stderr)
        propuestas["solo-llm"] = solo_llm(propuestas["hibrido"], prueba, exps, llm)
        from imputacion.evaluacion import analisis_llm

        for nombre in ("hibrido+llm", "solo-llm"):
            resultados[nombre] = evaluar(propuestas[nombre], gold_prueba, prueba, facturables)
            resultados[nombre]["analisis_llm"] = analisis_llm(propuestas["hibrido"], propuestas[nombre], gold_prueba)
    return resultados, propuestas


def _cliente_llm(a, salida: Path):
    from imputacion.motor.llm import ClienteMedido, crear_cliente

    cliente = crear_cliente(a.llm, a.llm_modelo, a.llm_url)
    nombre = cliente.modelo.replace(":", "_").replace("/", "_")
    return ClienteMedido(cliente, cache=salida / f"cache_llm_{a.llm}_{nombre}.jsonl")


def cmd_generar(a):
    print(Generador(semilla=a.semilla, dias=a.dias).guardar(Path(a.datos)))


def cmd_experimento(a):
    datos, salida = Path(a.datos), Path(a.salida)
    salida.mkdir(parents=True, exist_ok=True)
    corte = INICIO + timedelta(days=7)  # semana 1 = historial, semana 2 = prueba

    # 1) Semilla principal: resultados detallados + propuestas para la interfaz.
    if not (datos / "eventos.jsonl").exists():
        Generador(semilla=a.semilla).guardar(datos)
    for viejo in salida.glob("propuestas_*.json"):  # evita mezclar modos de ejecuciones anteriores
        viejo.unlink()
    llm = _cliente_llm(a, salida) if a.llm else None
    principal, propuestas = ejecutar_modos(datos, corte, llm)
    for nombre, p in propuestas.items():
        (salida / f"propuestas_{nombre}.json").write_text(
            json.dumps([b.to_dict() for b in p], ensure_ascii=False, indent=2), encoding="utf-8")

    # 2) Robustez: repetir con varias semillas (datasets distintos).
    por_semilla: dict[str, dict[str, list[float]]] = {}
    with tempfile.TemporaryDirectory() as tmp:
        for s in range(a.semillas):
            d = Path(tmp) / f"s{s}"
            Generador(semilla=1000 + s).guardar(d)
            res, _ = ejecutar_modos(d, corte)
            for modo, r in res.items():
                for m in METRICAS:
                    por_semilla.setdefault(modo, {}).setdefault(m, []).append(r[m])
    robustez = {
        modo: {m: {"media": round(statistics.mean(v), 1), "desv": round(statistics.pstdev(v), 1)} for m, v in ms.items()}
        for modo, ms in por_semilla.items()
    }
    resumen_llm = llm.resumen() | {"proveedor": a.llm} if llm else None
    (salida / "experimento.json").write_text(
        json.dumps({"semilla_principal": principal, "robustez": robustez, "llm": resumen_llm}, ensure_ascii=False, indent=2),
        encoding="utf-8")
    (salida / "informe.md").write_text(informe(principal, robustez, a.semillas, resumen_llm), encoding="utf-8")
    print((salida / "informe.md").read_text(encoding="utf-8"))


def informe(principal: dict, robustez: dict, n_semillas: int, llm: dict | None = None) -> str:
    L = ["# Resultados del experimento", "",
         "Historial = semana 1 (validada por la abogada). Evaluación = semana 2.", "",
         "## Comparativa de modos (semilla principal)", "",
         "| Modo | Cobertura | Precisión (min) | Exactitud global | Acierto bloques | Acierto top-3 | Bloques a revisar |",
         "|---|---|---|---|---|---|---|"]
    for modo, r in principal.items():
        L.append(f"| {modo} | {r['cobertura']}% | {r['precision_minutos']}% | {r['exactitud_global']}% | "
                 f"{r['acierto_bloques']}% | {r['acierto_top3']}% | {r['bloques_a_revisar']} |")
    ref = principal.get("hibrido+historial") or next(iter(principal.values()))
    if llm:
        tiempos = (f"{llm['segundos_media']} s de media por bloque · {llm['segundos_total']} s en total."
                   if llm["segundos_media"] else "todas las respuestas salieron de la caché (sin tiempos).")
        L += ["", f"**LLM:** {llm['proveedor']} · `{llm['modelo']}` · {llm['llamadas']} llamadas nuevas "
              f"({llm['desde_cache']} desde caché, {llm['errores']} errores) · " + tiempos,
              "Los modos con LLM solo se evalúan en la semilla principal (no en la tabla de robustez)."]
        for nombre in ("hibrido+llm", "solo-llm"):
            a = principal.get(nombre, {}).get("analisis_llm")
            if not a:
                continue
            L += ["", f"### {nombre}: cambios respecto al motor híbrido", ""]
            L += [f"- {c['inicio']} ({c['minutos']} min): motor {c['motor']} → LLM {c['llm']} · real {c['real']} · **{c['efecto']}**"
                  for c in a["cambios"]] or ["- Ningún cambio"]
            L += ["", f"### {nombre}: ¿sirve la confianza que declara el LLM?", "", "| Confianza declarada | Aciertos | Bloques |", "|---|---|---|"]
            L += [f"| {k} | {v['aciertos']} | {v['bloques']} |" for k, v in a["calibracion"].items()]
    L += ["", f"Techo teórico de cobertura (minutos con rastro digital): **{ref['techo_por_falta_de_rastro']}%**. "
          "El resto es trabajo sin huella (llamadas al móvil, reuniones presenciales) que el sistema no puede ver.", "",
          f"## Robustez ({n_semillas} datasets con semillas distintas, media ± desviación)", "",
          "| Modo | " + " | ".join(METRICAS) + " |", "|---" * (len(METRICAS) + 1) + "|"]
    for modo, ms in robustez.items():
        L.append(f"| {modo} | " + " | ".join(f"{ms[m]['media']} ± {ms[m]['desv']}" for m in METRICAS) + " |")
    L += ["", "## Acierto por dificultad del evento (hibrido+historial)", "", "| Dificultad | Acierto | Eventos |", "|---|---|---|"]
    for d, v in ref.get("por_dificultad", {}).items():
        L.append(f"| {d} | {v['acierto']}% | {v['eventos']} |")
    L += ["", "## Curva confianza → precisión (hibrido+historial)", "",
          "Si solo se auto-aceptan los bloques con confianza ≥ umbral:", "", "| Umbral | Cobertura | Precisión |", "|---|---|---|"]
    for c in ref["curva_confianza"]:
        L.append(f"| {c['umbral']} | {c['cobertura']}% | {c['precision']}% |")
    L += ["", "## Confusiones más frecuentes (hibrido+historial)", ""]
    L += [f"- {c['real']} → propuesto {c['propuesto']} ({c['veces']})" for c in ref["confusiones"]] or ["- Ninguna"]
    L += ["", "## Errores más grandes (hibrido+historial)", ""]
    for e in ref["errores"][:8]:
        L.append(f"- **{e['inicio']}** ({e['minutos']} min): real {e['real']}, propuesto {e['propuesto']} "
                 f"(confianza {e['confianza']}). Motivo: {e['explicacion'][0]}")
    return "\n".join(L) + "\n"


def cmd_llm_prueba(a):
    """Manda un único bloque dudoso al LLM y enseña todo el intercambio."""
    from imputacion.motor.llm import SISTEMA, construir_mensaje, interpretar

    exps, eventos, _ = _cargar(Path(a.datos))
    prueba = [e for e in eventos if e.inicio.date() >= INICIO + timedelta(days=7)]
    bloques = MotorImputacion(exps, "hibrido").proponer(prueba)
    bloque = min(bloques, key=lambda b: b.confianza)  # el más dudoso
    por_id = {e.id: e for e in eventos}
    mensaje = construir_mensaje(bloque, [por_id[i] for i in bloque.eventos], exps, incluir_propuesta=False)
    llm = _cliente_llm(a, Path("results"))
    print(f"Proveedor: {a.llm} · modelo: {llm.modelo}\n")
    print("=== MENSAJE ENVIADO (sin la lista de expedientes) ===")
    print(mensaje.split("\n\n", 1)[-1], "\n")
    t0 = time.perf_counter()
    try:
        respuesta = llm.completar(SISTEMA, mensaje)
    except Exception as exc:
        print(f"ERROR al llamar al LLM: {type(exc).__name__}: {exc}")
        if a.llm == "ollama":
            print("¿Está Ollama abierto y has descargado el modelo? Prueba:  ollama pull " + llm.modelo)
        sys.exit(1)
    print(f"=== RESPUESTA ({time.perf_counter() - t0:.1f} s) ===\n{respuesta}\n")
    r = interpretar(respuesta, {e.id for e in exps})
    real = por_id[bloque.eventos[0]]
    print("=== INTERPRETADA ===")
    print(json.dumps(r, ensure_ascii=False, indent=2) if r else "No válida (no es JSON o inventa un expediente)")
    print(f"\nMotor híbrido: {bloque.expediente} (confianza {bloque.confianza}) · Respuesta correcta: "
          f"{next(b.expediente for b in cargar_bloques_gold(Path(a.datos) / 'bloques_gold.json') if b.id == real.gold_bloque)}")


def _args_llm(p, obligatorio=False):
    p.add_argument("--llm", choices=["ollama", "openai", "anthropic"], required=obligatorio,
                   help="proveedor del LLM (ollama = modelo local)")
    p.add_argument("--llm-modelo", help="p. ej. qwen2.5:7b, llama3.1:8b, claude-haiku-5-5")
    p.add_argument("--llm-url", help="URL de una API compatible con OpenAI (por defecto, la de Ollama)")


def main(argv=None):
    ap = argparse.ArgumentParser(prog="imputacion", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--datos", default="data")
    sub = ap.add_subparsers(dest="cmd", required=True)
    g = sub.add_parser("generar", help="Genera el dataset sintético")
    g.add_argument("--semilla", type=int, default=42)
    g.add_argument("--dias", type=int, default=10)
    g.set_defaults(func=cmd_generar)
    e = sub.add_parser("experimento", help="Compara los modos del motor y escribe el informe")
    e.add_argument("--salida", default="results")
    e.add_argument("--semilla", type=int, default=42)
    e.add_argument("--semillas", type=int, default=5, help="nº de datasets extra para medir robustez")
    _args_llm(e)
    e.set_defaults(func=cmd_experimento)
    t = sub.add_parser("llm-prueba", help="Comprueba que el LLM responde con un bloque de ejemplo")
    _args_llm(t, obligatorio=True)
    t.set_defaults(func=cmd_llm_prueba)
    a = ap.parse_args(argv)
    a.func(a)


if __name__ == "__main__":
    main()
