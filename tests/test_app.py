"""Prueba de humo de la interfaz Streamlit (requiere haber ejecutado `imputacion experimento`)."""

from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[1]
pytest.importorskip("streamlit")


@pytest.mark.skipif(not (RAIZ / "results" / "experimento.json").exists(), reason="sin resultados")
def test_app_carga_y_valida():
    from streamlit.testing.v1 import AppTest

    at = AppTest.from_file(str(RAIZ / "app" / "validacion.py"), default_timeout=60).run()
    assert not at.exception
    assert len(at.expander) > 0
    at.button[0].click().run()  # aceptar propuestas de alta confianza
    assert not at.exception
