"""Prueba de integración de la capa LLM contra un servidor que imita la API de Ollama.

No necesita Ollama ni red: levanta en local un servidor HTTP con el mismo endpoint
(``/v1/chat/completions``) y comprueba todo el camino real: cliente OpenAI,
seudonimización, interpretación de la respuesta, caché y modos del experimento.
"""

from __future__ import annotations

import json
import re
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest

pytest.importorskip("openai")

from imputacion.motor.llm import ClienteMedido, crear_cliente, refinar, solo_llm  # noqa: E402

RECIBIDOS: list[str] = []


class FalsoOllama(BaseHTTPRequestHandler):
    """Responde como un modelo «razonador»: pensamiento + JSON. Elige el expediente
    cuya referencia aparece en el bloque; si no hay, contesta null."""

    def do_POST(self):  # noqa: N802
        cuerpo = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        mensaje = cuerpo["messages"][-1]["content"]
        RECIBIDOS.append(mensaje)
        bloque = mensaje.split("BLOQUE", 1)[-1]
        m = re.search(r"(20\d\d)[-/ ](\d{4})", bloque)
        exp = f"EXP-{m.group(1)}-{m.group(2)}" if m else None
        contenido = "<think>Voy a mirar la carpeta {raro}</think>" + json.dumps(
            {"expediente": exp, "confianza": 0.9 if exp else 0.1, "explicacion": "referencia en la ruta",
             "descripcion": "Trabajo en el expediente"})
        datos = json.dumps({"id": "x", "object": "chat.completion", "created": 0, "model": cuerpo["model"],
                            "choices": [{"index": 0, "finish_reason": "stop",
                                         "message": {"role": "assistant", "content": contenido}}]}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(datos)))
        self.end_headers()
        self.wfile.write(datos)

    def log_message(self, *args):
        pass


@pytest.fixture()
def servidor():
    srv = HTTPServer(("127.0.0.1", 0), FalsoOllama)
    hilo = threading.Thread(target=srv.serve_forever, daemon=True)
    hilo.start()
    yield f"http://127.0.0.1:{srv.server_port}/v1"
    srv.shutdown()


def test_modos_llm_contra_servidor_tipo_ollama(servidor, tmp_path):
    from tests.test_motor import EXPS, ev  # reutiliza los expedientes de prueba
    from imputacion.motor.motor import MotorImputacion

    carpeta = "C:\\OneDrive\\Expedientes\\2026-0003 Breogán - Despido\\"
    eventos = [
        ev(1, 0, 10, "Hola", tipo="correo_recibido", participantes=["jf@riasaltas.example"]),  # dudoso
        ev(2, 60, 20, "Carta.docx - Word", ruta=carpeta + "Carta.docx"),  # claro
    ]
    bloques = MotorImputacion(EXPS, "reglas").proponer(eventos)
    llm = ClienteMedido(crear_cliente("ollama", "modelo-falso", servidor), cache=tmp_path / "cache.jsonl")

    RECIBIDOS.clear()
    refinado = refinar(bloques, eventos, EXPS, llm)
    assert len(RECIBIDOS) == 1  # solo el bloque dudoso
    assert "jf@" not in RECIBIDOS[0] and "@riasaltas.example" in RECIBIDOS[0]  # seudonimizado
    assert refinado[1] == bloques[1]

    todo = solo_llm(bloques, eventos, EXPS, llm)
    assert "PROPUESTA ACTUAL" not in RECIBIDOS[-1]  # el modo «solo LLM» no ve al motor
    assert todo[1].expediente == "EXP-2026-0003" and todo[1].fuente == "llm"
    assert todo[0].expediente is None and todo[0].estado == "sin_evidencia"

    # Segunda pasada: todo sale de la caché, sin llamar al servidor
    n = len(RECIBIDOS)
    llm2 = ClienteMedido(crear_cliente("ollama", "modelo-falso", servidor), cache=tmp_path / "cache.jsonl")
    solo_llm(bloques, eventos, EXPS, llm2)
    assert len(RECIBIDOS) == n and llm2.desde_cache == 2


def test_ollama_apagado_no_rompe_el_flujo(tmp_path):
    from tests.test_motor import EXPS, ev
    from imputacion.motor.motor import MotorImputacion

    eventos = [ev(1, 0, 10, "Hola", tipo="correo_recibido", participantes=["jf@riasaltas.example"])]
    bloques = MotorImputacion(EXPS, "reglas").proponer(eventos)
    cliente = crear_cliente("ollama", "x", "http://127.0.0.1:9/v1")  # puerto cerrado
    cliente.cliente = cliente.cliente.with_options(max_retries=0, timeout=2)
    salida = refinar(bloques, eventos, EXPS, ClienteMedido(cliente))
    assert salida[0].expediente == bloques[0].expediente
    assert any("LLM no disponible" in linea for linea in salida[0].explicacion)


class LLMDeReferencia:
    """Responde siempre con la referencia que encuentre en el bloque (sin red)."""

    modelo = "referencia"

    def completar(self, sistema, mensaje):
        m = re.search(r"(20\d\d)[-/ ](\d{4})", mensaje.split("BLOQUE", 1)[-1])
        exp = f"{m.group(1)}-{m.group(2)}" if m else None  # sin prefijo EXP-: se normaliza
        return json.dumps({"expediente": exp, "confianza": 0.9, "explicacion": "ref", "descripcion": "x"})


def test_experimento_con_llm_genera_informe_completo(tmp_path):
    from datetime import date

    from imputacion.cli import ejecutar_modos, informe
    from imputacion.motor.llm import ClienteMedido
    from imputacion.sintetico.generador import Generador

    Generador(semilla=5).guardar(tmp_path)
    llm = ClienteMedido(LLMDeReferencia())
    res, props = ejecutar_modos(tmp_path, date(2026, 11, 9), llm)
    assert {"hibrido+llm", "solo-llm"} <= set(res)
    assert "analisis_llm" in res["solo-llm"]
    texto = informe(res, {}, 0, llm.resumen() | {"proveedor": "falso"})
    assert "### solo-llm: ¿sirve la confianza" in texto and "**LLM:**" in texto
