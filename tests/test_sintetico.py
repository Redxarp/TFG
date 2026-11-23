from imputacion.sintetico.generador import Generador


def test_generacion_determinista_y_coherente():
    a = Generador(semilla=7, dias=3).generar()
    b = Generador(semilla=7, dias=3).generar()
    assert [e.to_dict() for e in a[1]] == [e.to_dict() for e in b[1]]

    _, eventos, bloques = a
    ids_bloques = {x.id for x in bloques}
    assert eventos and bloques
    assert all(e.fin > e.inicio for e in eventos)
    assert all(e.gold_bloque in ids_bloques for e in eventos)
    assert {e.dificultad for e in eventos} <= {"facil", "media", "dificil"}
    # Los bloques gold no se solapan
    ordenados = sorted(bloques, key=lambda x: x.inicio)
    assert all(x.fin <= y.inicio for x, y in zip(ordenados, ordenados[1:]))
    # Jornadas razonables (entre 6 y 10 horas)
    por_dia = {}
    for x in bloques:
        por_dia[x.inicio.date()] = por_dia.get(x.inicio.date(), 0) + x.minutos
    assert all(360 <= m <= 600 for m in por_dia.values())


def test_resultados_no_dependen_de_pythonhashseed(tmp_path):
    """Los empates entre expedientes se resuelven de forma estable."""
    import os
    import subprocess
    import sys

    salidas = []
    for semilla in ("1", "2"):
        res = subprocess.run(
            [sys.executable, "-c",
             "import json; from imputacion.cli import ejecutar_modos; from imputacion.sintetico.generador import Generador;"
             "from pathlib import Path; from datetime import date;"
             f"d=Path(r'{tmp_path}')/'d'; Generador(semilla=42).guardar(d);"
             "r,_=ejecutar_modos(d, date(2026,11,9)); print(json.dumps({m:v['precision_minutos'] for m,v in r.items()}))"],
            capture_output=True, text=True, env={**os.environ, "PYTHONHASHSEED": semilla}, check=True)
        salidas.append(res.stdout)
    assert salidas[0] == salidas[1]
