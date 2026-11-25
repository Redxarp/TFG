from datetime import datetime, timedelta

import pytest

from imputacion.evaluacion import evaluar
from imputacion.modelos import BloqueGold, Evento, Expediente
from imputacion.motor.historial import Historial
from imputacion.motor.llm import interpretar, refinar, seudonimizar
from imputacion.motor.motor import MotorImputacion, combinar
from imputacion.motor.reglas import ReglasExpedientes
from imputacion.modelos import Evidencia

T0 = datetime(2026, 11, 2, 9, 0)

EXPS = [
    Expediente(id="EXP-2026-0001", cliente="Conservas Rías Altas S.L.", asunto="Reclamación de cantidad",
               materia="Procesal", contraparte="Distribuciones Meseta S.A.", dominio_cliente="riasaltas.example",
               carpeta="2026-0001 Rías Altas - Reclamación", contactos=["jf@riasaltas.example"],
               equipo=["jvarela@vento.example"], palabras_clave=["demanda", "juicio ordinario"]),
    Expediente(id="EXP-2026-0002", cliente="Conservas Rías Altas S.L.", asunto="Contratos de suministro",
               materia="Mercantil", dominio_cliente="riasaltas.example", carpeta="2026-0002 Rías Altas - Contratos",
               contactos=["jf@riasaltas.example"], palabras_clave=["contrato de suministro"]),
    Expediente(id="EXP-2026-0003", cliente="Naviera Breogán S.A.", asunto="Despido disciplinario", materia="Laboral",
               dominio_cliente="navierabreogan.example", carpeta="2026-0003 Breogán - Despido",
               contactos=["rrhh@navierabreogan.example"], palabras_clave=["despido", "carta de despido"]),
]


def ev(i, ini_min, dur, titulo, tipo="documento", participantes=(), ruta=None, gold=None):
    ini = T0 + timedelta(minutes=ini_min)
    return Evento(id=f"e{i}", inicio=ini, fin=ini + timedelta(minutes=dur), tipo=tipo, app="X", titulo=titulo,
                  participantes=list(participantes), ruta=ruta, gold_expediente=gold, gold_bloque="b1")


# ------------------------------------------------------------------ reglas

def test_carpeta_del_expediente_es_evidencia_fuerte():
    r = ReglasExpedientes(EXPS)
    e = ev(1, 0, 10, "Escrito.docx - Word", ruta="C:\\OneDrive\\Expedientes\\2026-0003 Breogán - Despido\\Escrito.docx")
    evid = r.evidencias(e)
    assert evid[0].expediente == "EXP-2026-0003" and evid[0].peso > 0.9


def test_referencia_en_asunto():
    evid = ReglasExpedientes(EXPS).evidencias(ev(1, 0, 3, "[Ref. 2026-0002] Comentarios", tipo="correo_recibido"))
    assert any(x.expediente == "EXP-2026-0002" and x.peso >= 0.9 for x in evid)


def test_contacto_compartido_es_ambiguo():
    evid = ReglasExpedientes(EXPS).evidencias(ev(1, 0, 3, "Hola", tipo="correo_recibido", participantes=["jf@riasaltas.example"]))
    pesos = {x.expediente: x.peso for x in evid}
    assert set(pesos) >= {"EXP-2026-0001", "EXP-2026-0002"}
    assert pesos["EXP-2026-0001"] == pesos["EXP-2026-0002"] < 0.9


def test_contacto_unico_es_fuerte():
    evid = ReglasExpedientes(EXPS).evidencias(ev(1, 0, 3, "Hola", participantes=["rrhh@navierabreogan.example"]))
    assert max(evid, key=lambda x: x.peso).expediente == "EXP-2026-0003"


def test_combinar_es_or_ruidoso():
    p = combinar([Evidencia("A", 0.5, "", "x"), Evidencia("A", 0.5, "", "x"), Evidencia("B", 0.2, "", "x")])
    assert p["A"] == pytest.approx(0.75) and p["B"] == pytest.approx(0.2)


# ------------------------------------------------------------------ segmentación

def test_interrupcion_breve_se_absorbe_y_genericos_heredan_contexto():
    carpeta = "C:\\OneDrive\\Expedientes\\2026-0003 Breogán - Despido\\"
    eventos = [
        ev(1, 0, 20, "Carta.docx - Word", ruta=carpeta + "Carta.docx"),
        ev(2, 20, 2, "[Ref. 2026-0002] dudas", tipo="correo_recibido"),  # interrupción de otro asunto
        ev(3, 22, 2, "Bandeja de entrada - Outlook", tipo="generico"),
        ev(4, 24, 15, "Carta.docx - Word", ruta=carpeta + "Carta.docx"),
    ]
    bloques = MotorImputacion(EXPS, "reglas").proponer(eventos)
    assert len(bloques) == 1
    b = bloques[0]
    assert b.expediente == "EXP-2026-0003" and b.estado == "propuesto"
    assert any("interrupción" in linea for linea in b.explicacion)
    assert b.horas_facturables == 0.7  # 39 min -> 0,7 h


def test_hueco_largo_corta_bloques():
    carpeta = "C:\\OneDrive\\Expedientes\\2026-0003 Breogán - Despido\\"
    eventos = [ev(1, 0, 20, "A.docx", ruta=carpeta + "A.docx"), ev(2, 60, 20, "A.docx", ruta=carpeta + "A.docx")]
    assert len(MotorImputacion(EXPS, "reglas").proponer(eventos)) == 2


def test_sin_senales_queda_sin_evidencia():
    bloques = MotorImputacion(EXPS, "reglas").proponer([ev(1, 0, 10, "Nueva pestaña - Microsoft Edge", tipo="generico")])
    assert bloques[0].expediente is None and bloques[0].estado == "sin_evidencia"


def test_modo_invalido():
    with pytest.raises(ValueError):
        MotorImputacion(EXPS, "magia")


# ------------------------------------------------------------------ historial

def test_historial_aprende_companeros():
    entreno = [ev(i, i * 10, 5, "Re: lo que hablamos", tipo="correo_recibido", participantes=["pcastro@vento.example"])
               for i in range(3)]
    h = Historial().aprender(entreno, {e.id: "EXP-2026-0003" for e in entreno})
    evid = h.evidencias(ev(9, 100, 5, "Otra cosa", tipo="correo_recibido", participantes=["pcastro@vento.example"]))
    assert evid and evid[0].expediente == "EXP-2026-0003"


# ------------------------------------------------------------------ evaluación

def test_metricas_basicas():
    carpeta = "C:\\OneDrive\\Expedientes\\2026-0003 Breogán - Despido\\"
    eventos = [ev(1, 0, 30, "A.docx", ruta=carpeta + "A.docx")]
    gold = [BloqueGold("b1", T0, T0 + timedelta(minutes=30), "EXP-2026-0003", "trabajo"),
            BloqueGold("b2", T0 + timedelta(minutes=30), T0 + timedelta(minutes=60), "EXP-2026-0001", "llamada", sin_rastro=True)]
    r = evaluar(MotorImputacion(EXPS, "reglas").proponer(eventos), gold)
    assert r["cobertura"] == 50.0 and r["precision_minutos"] == 100.0 and r["exactitud_global"] == 50.0
    assert r["techo_por_falta_de_rastro"] == 50.0 and r["acierto_bloques"] == 100.0


# ------------------------------------------------------------------ LLM (sin red)

def test_seudonimiza_correos_conservando_dominio():
    s = seudonimizar("Escribe a jf@riasaltas.example ya")
    assert "jf@" not in s and "@riasaltas.example" in s


def test_seudonimiza_nombre_suelto_en_titulos():
    s = seudonimizar("Llamada de Teams con jfernandez con jfernandez@riasaltas.example")
    assert "jfernandez" not in s
    alias = s.split("con ")[1].strip()
    assert s.count(alias) == 2  # mismo alias en el título y en el correo


def test_interpretar_descarta_expedientes_inventados():
    ids = {e.id for e in EXPS}
    assert interpretar('{"expediente": "EXP-9999", "confianza": 0.9}', ids) is None
    assert interpretar("no es json", ids) is None
    r = interpretar('Claro: {"expediente": "EXP-2026-0001", "confianza": 1.4, "explicacion": "x", "descripcion": "y"}', ids)
    assert r["expediente"] == "EXP-2026-0001" and r["confianza"] == 1.0


class LLMFalso:
    def __init__(self):
        self.mensajes = []

    def completar(self, sistema, mensaje):
        self.mensajes.append(mensaje)
        return '{"expediente": "EXP-2026-0002", "confianza": 0.8, "explicacion": "habla del suministro", "descripcion": "Revisión contrato"}'


def test_refinar_solo_bloques_dudosos_y_sin_datos_personales():
    eventos = [ev(1, 0, 10, "Hola", tipo="correo_recibido", participantes=["jf@riasaltas.example"]),
               ev(2, 60, 10, "B.docx", ruta="C:\\OneDrive\\Expedientes\\2026-0003 Breogán - Despido\\B.docx")]
    bloques = MotorImputacion(EXPS, "reglas").proponer(eventos)
    llm = LLMFalso()
    salida = refinar(bloques, eventos, EXPS, llm, umbral=0.6)
    assert len(llm.mensajes) == 1  # solo el bloque ambiguo
    assert "jf@" not in llm.mensajes[0]
    assert salida[0].expediente == "EXP-2026-0002" and salida[0].fuente == "llm"
    assert salida[1].fuente == "motor"


# ------------------------------------------------------------------ mejoras tras el análisis de errores

def test_nombre_del_despacho_no_es_alias_de_cliente():
    exps = EXPS + [Expediente(id="INT-GEST", cliente="Vento (interno)", asunto="Gestión", materia="Interno", facturable=False)]
    evid = ReglasExpedientes(exps).evidencias(ev(1, 0, 2, "Bandeja de entrada - asouto@vento.example - Outlook", tipo="generico"))
    assert evid == []


def test_contexto_desempata_contacto_compartido():
    carpeta = "C:\\OneDrive\\Expedientes\\2026-0002 Rías Altas - Contratos\\"
    eventos = [
        ev(1, 0, 20, "Contrato.docx - Word", ruta=carpeta + "Contrato.docx"),
        ev(2, 20, 12, "Llamada de Teams con jf", tipo="llamada", participantes=["jf@riasaltas.example"]),
    ]
    con = MotorImputacion(EXPS, "reglas").proponer(eventos)
    assert [b.expediente for b in con] == ["EXP-2026-0002"]
    assert any("Contexto" in linea for linea in con[0].explicacion)


def test_empate_no_sale_como_seguro():
    eventos = [ev(1, 0, 15, "Llamada de Teams con jf", tipo="llamada", participantes=["jf@riasaltas.example"])]
    b = MotorImputacion(EXPS, "reglas").proponer(eventos)[0]
    assert b.estado == "revisar" and b.confianza < 0.1


def test_restaurar_deshace_la_seudonimizacion_en_local():
    from imputacion.motor.llm import restaurar

    e = ev(1, 0, 5, "Llamada", tipo="llamada", participantes=["jf@riasaltas.example"])
    alias = seudonimizar("jf@riasaltas.example").split("@")[0]
    assert restaurar(f"Llamada con {alias} sobre la demanda", [e]) == "Llamada con jf sobre la demanda"


def test_normaliza_formato_de_id_pero_no_inventa():
    from imputacion.motor.llm import normalizar_id

    ids = {e.id for e in EXPS} | {"INT-GEST"}
    assert normalizar_id("2026-0003", ids) == "EXP-2026-0003"
    assert normalizar_id("exp-2026-0001", ids) == "EXP-2026-0001"
    assert normalizar_id("int-gest", ids) == "INT-GEST"
    assert normalizar_id("2026-9999", ids) is None


class LLMSinOpinion:
    modelo = "x"

    def completar(self, sistema, mensaje):
        return '{"expediente": null, "confianza": 0.1, "explicacion": "no sé", "descripcion": ""}'


def test_el_llm_no_puede_borrar_una_propuesta():
    eventos = [ev(1, 0, 15, "Llamada de Teams con jf", tipo="llamada", participantes=["jf@riasaltas.example"])]
    bloques = MotorImputacion(EXPS, "reglas").proponer(eventos)
    salida = refinar(bloques, eventos, EXPS, LLMSinOpinion())
    assert salida[0].expediente == bloques[0].expediente and salida[0].estado == "revisar"
    assert any("sin información suficiente" in linea for linea in salida[0].explicacion)
