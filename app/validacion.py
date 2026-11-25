"""Interfaz de validación (PoC) con Streamlit.

Ejecutar desde la raíz del repositorio:

    imputacion experimento          # genera results/
    streamlit run app/validacion.py
"""

from __future__ import annotations

import json
from collections import defaultdict
from datetime import datetime
from pathlib import Path

import pandas as pd
import streamlit as st

RAIZ = Path(__file__).resolve().parents[1]
DATOS, RESULTADOS = RAIZ / "data", RAIZ / "results"

st.set_page_config(page_title="Imputación de horas · PoC", layout="wide")


@st.cache_data
def cargar():
    exps = {e["id"]: e for e in json.loads((DATOS / "expedientes.json").read_text(encoding="utf-8"))}
    eventos = {}
    with open(DATOS / "eventos.jsonl", encoding="utf-8") as f:
        for linea in f:
            e = json.loads(linea)
            eventos[e["id"]] = e
    gold = json.loads((DATOS / "bloques_gold.json").read_text(encoding="utf-8"))
    propuestas = {p.stem.removeprefix("propuestas_"): json.loads(p.read_text(encoding="utf-8"))
                  for p in sorted(RESULTADOS.glob("propuestas_*.json"))}
    experimento = json.loads((RESULTADOS / "experimento.json").read_text(encoding="utf-8")) \
        if (RESULTADOS / "experimento.json").exists() else None
    return exps, eventos, gold, propuestas, experimento


if not (RESULTADOS / "experimento.json").exists():
    st.error("No hay resultados. Ejecuta primero `imputacion experimento` en la raíz del repositorio.")
    st.stop()

exps, eventos, gold, propuestas, experimento = cargar()
etiqueta = {k: f"{k} · {v['cliente']} — {v['asunto']}" for k, v in exps.items()}
opciones = [None, *exps.keys()]


def nombre(exp_id):
    return "— sin asignar —" if exp_id is None else etiqueta[exp_id]


def gold_mayoritario(ini: str, fin: str) -> str | None:
    a, b = datetime.fromisoformat(ini), datetime.fromisoformat(fin)
    minutos = defaultdict(float)
    for g in gold:
        gi, gf = datetime.fromisoformat(g["inicio"]), datetime.fromisoformat(g["fin"])
        solape = (min(b, gf) - max(a, gi)).total_seconds()
        if solape > 0:
            minutos[g["expediente"]] += solape
    return max(minutos, key=minutos.get) if minutos else None


# ------------------------------------------------------------------ barra lateral
with st.sidebar:
    st.header("Configuración")
    modos = list(propuestas)
    modo = st.selectbox("Modo del motor", modos, index=modos.index("hibrido+historial") if "hibrido+historial" in modos else 0)
    bloques = propuestas[modo]
    dias = sorted({b["inicio"][:10] for b in bloques})
    semana = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]
    dia = st.selectbox("Día", dias, format_func=lambda d: f"{semana[datetime.fromisoformat(d).weekday()]} "
                                                          f"{datetime.fromisoformat(d):%d/%m/%Y}")
    ver_gold = st.toggle("Modo evaluación (mostrar la verdad)", value=False,
                         help="Solo existe en el dataset sintético. Muestra si cada propuesta era correcta.")
    st.caption("Usuaria simulada: Ana Souto, asociada senior. Datos 100 % sintéticos.")

if "validaciones" not in st.session_state:
    st.session_state.validaciones = {}
val = st.session_state.validaciones

tab_dia, tab_metricas = st.tabs(["Mi día", "Métricas del experimento"])

# ------------------------------------------------------------------ pestaña día
with tab_dia:
    del_dia = [b for b in bloques if b["inicio"].startswith(dia)]
    total_h = sum(b["horas_facturables"] for b in del_dia if b["expediente"])
    revisar = sum(1 for b in del_dia if b["estado"] != "propuesto" and b["id"] not in val)
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Bloques propuestos", len(del_dia))
    c2.metric("Horas propuestas", f"{total_h:.1f} h")
    c3.metric("Pendientes de revisar", revisar)
    c4.metric("Validados", sum(1 for b in del_dia if b["id"] in val))

    if st.button("Aceptar todas las propuestas de alta confianza", type="primary"):
        for b in del_dia:
            if b["estado"] == "propuesto" and b["id"] not in val:
                val[b["id"]] = {"expediente": b["expediente"], "accion": "aceptado"}
        st.rerun()

    for b in del_dia:
        ini, fin = b["inicio"][11:16], b["fin"][11:16]
        icono = {"propuesto": "🟢", "revisar": "🟠", "sin_evidencia": "⚪"}[b["estado"]]
        hecho = val.get(b["id"])
        final = hecho["expediente"] if hecho else b["expediente"]
        cabecera = f"{icono} **{ini}–{fin}** · {b['horas_facturables']:.1f} h · {nombre(final)}"
        if hecho:
            cabecera += f"  ✔ {hecho['accion']}"
        if ver_gold:
            real = gold_mayoritario(b["inicio"], b["fin"])
            cabecera += "  · ✅ correcto" if real == b["expediente"] else f"  · ❌ real: {real}"
        with st.expander(cabecera, expanded=b["estado"] != "propuesto" and not hecho):
            izq, der = st.columns([3, 2])
            with izq:
                st.markdown(f"**Descripción propuesta:** {b['descripcion']}")
                st.markdown(f"**Confianza:** {b['confianza']:.0%}")
                st.markdown("**¿Por qué?**")
                for linea in b["explicacion"]:
                    st.markdown(f"- {linea}")
                if b["alternativas"]:
                    st.caption("Alternativas: " + " · ".join(f"{a} ({p:.0%})" for a, p in b["alternativas"]))
            with der:
                elegido = st.selectbox("Imputar a", opciones, index=opciones.index(final) if final in opciones else 0,
                                       format_func=nombre, key=f"sel_{b['id']}")
                a1, a2 = st.columns(2)
                if a1.button("Aceptar", key=f"ok_{b['id']}"):
                    val[b["id"]] = {"expediente": elegido,
                                    "accion": "aceptado" if elegido == b["expediente"] else "corregido"}
                    st.rerun()
                if a2.button("Deshacer", key=f"undo_{b['id']}", disabled=not hecho):
                    val.pop(b["id"], None)
                    st.rerun()
            filas = [{"hora": f"{eventos[i]['inicio'][11:16]}–{eventos[i]['fin'][11:16]}",
                      "tipo": eventos[i]["tipo"], "título": eventos[i]["titulo"],
                      "participantes": ", ".join(eventos[i]["participantes"])} for i in b["eventos"]]
            st.dataframe(pd.DataFrame(filas), hide_index=True, width="stretch")

    if val:
        st.download_button("Descargar validaciones (JSON)", json.dumps(val, ensure_ascii=False, indent=2),
                           file_name=f"validaciones_{dia}.json", mime="application/json")

# ------------------------------------------------------------------ pestaña métricas
with tab_metricas:
    principal = experimento["semilla_principal"]
    filas = [{"modo": m, **{k: r[k] for k in ["cobertura", "precision_minutos", "exactitud_global", "acierto_bloques",
                                               "acierto_top3", "bloques_a_revisar"]}} for m, r in principal.items()]
    st.subheader("Comparativa de modos (semana 2)")
    st.dataframe(pd.DataFrame(filas), hide_index=True, width="stretch")
    r = principal.get(modo)
    if r is None:
        st.info("Este modo no está en el último experimento. Vuelve a ejecutar `imputacion experimento`.")
        st.stop()
    st.subheader(f"Curva confianza → precisión · {modo}")
    curva = pd.DataFrame(r["curva_confianza"]).set_index("umbral")
    st.line_chart(curva[["cobertura", "precision"]])
    st.caption(f"Techo de cobertura por trabajo sin rastro digital: {r['techo_por_falta_de_rastro']} %")
    st.subheader("Errores más grandes")
    st.dataframe(pd.DataFrame(r["errores"]), hide_index=True, width="stretch")
