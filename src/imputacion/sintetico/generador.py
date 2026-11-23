"""Generador de trazas sintéticas de actividad de un abogado.

Simula ``dias`` laborables de trabajo de una asociada senior y produce:

* ``expedientes.json``: catálogo de expedientes (como vendría del software de gestión).
* ``eventos.jsonl``: señales de actividad (ventanas, correos, reuniones...) en el
  formato que generarían el agente local y Microsoft Graph.
* ``bloques_gold.json``: la verdad de referencia, es decir, cómo imputaría su
  tiempo la abogada. Solo existe en el sintético y sirve para medir el acierto.

La generación es determinista para una semilla dada, así los experimentos son
reproducibles.
"""

from __future__ import annotations

import json
import random
from dataclasses import asdict
from datetime import date, datetime, timedelta
from pathlib import Path

from imputacion.modelos import BloqueGold, Evento, Expediente
from imputacion.sintetico import catalogo as cat

RUTA_EXPEDIENTES = "C:\\Users\\asouto\\OneDrive - Vento\\Expedientes\\{carpeta}\\{fichero}"
RUTA_DESCARGAS = "C:\\Users\\asouto\\Downloads\\{fichero}"
RUTA_ESCRITORIO = "C:\\Users\\asouto\\Desktop\\{fichero}"
NO_INFORMATIVOS = ("Documento", "borrador", "Notas_reunion")


def _minutos(m: float) -> timedelta:
    return timedelta(minutes=m)


class Generador:
    def __init__(self, semilla: int = 42, inicio: date = date(2026, 11, 2), dias: int = 10):
        self.rng = random.Random(semilla)
        self.inicio = inicio
        self.dias = dias
        self.expedientes = {e["id"]: Expediente(**e) for e in cat.EXPEDIENTES}
        self.eventos: list[Evento] = []
        self.bloques: list[BloqueGold] = []
        # contacto -> expedientes en los que aparece (para anotar la dificultad)
        self._contacto_exps: dict[str, set[str]] = {}
        for e in self.expedientes.values():
            for c in e.contactos:
                self._contacto_exps.setdefault(c, set()).add(e.id)
        self._dominio_exps: dict[str, set[str]] = {}
        for e in self.expedientes.values():
            if e.dominio_cliente:
                self._dominio_exps.setdefault(e.dominio_cliente, set()).add(e.id)

    # ------------------------------------------------------------ API pública

    def generar(self) -> tuple[list[Expediente], list[Evento], list[BloqueGold]]:
        d = self.inicio
        hechos = 0
        while hechos < self.dias:
            if d.weekday() < 5:
                self._dia(d)
                hechos += 1
            d += timedelta(days=1)
        self.eventos.sort(key=lambda e: e.inicio)
        return list(self.expedientes.values()), self.eventos, self.bloques

    def guardar(self, carpeta: Path) -> dict:
        carpeta = Path(carpeta)
        carpeta.mkdir(parents=True, exist_ok=True)
        exps, eventos, bloques = self.generar()
        (carpeta / "expedientes.json").write_text(
            json.dumps([asdict(e) for e in exps], ensure_ascii=False, indent=2), encoding="utf-8"
        )
        with open(carpeta / "eventos.jsonl", "w", encoding="utf-8") as f:
            for ev in eventos:
                f.write(json.dumps(ev.to_dict(), ensure_ascii=False) + "\n")
        (carpeta / "bloques_gold.json").write_text(
            json.dumps([b.to_dict() for b in bloques], ensure_ascii=False, indent=2), encoding="utf-8"
        )
        return {"expedientes": len(exps), "eventos": len(eventos), "bloques_gold": len(bloques)}

    # ------------------------------------------------------------ un día

    def _dia(self, d: date) -> None:
        r = self.rng
        t = datetime(d.year, d.month, d.day, 8, 45) + _minutos(r.randint(0, 30))
        fin_dia = datetime(d.year, d.month, d.day, 18, 45) + _minutos(r.randint(0, 45))

        # Agenda fija: (inicio, duración, tipo)
        agenda: list[tuple[datetime, int, str]] = []
        comida = datetime(d.year, d.month, d.day, 14, 0) + _minutos(r.randint(0, 20))
        agenda.append((comida, r.randint(60, 80), "comida"))
        if d.weekday() == 0:
            agenda.append((datetime(d.year, d.month, d.day, 9, 30), 45, "comite"))
        if d.weekday() == 2:
            agenda.append((datetime(d.year, d.month, d.day, 16, 0), 60, "webinar"))
        if d.weekday() == 4:
            agenda.append((datetime(d.year, d.month, d.day, 17, 30), 20, "imputacion"))
        agenda.sort()

        while t < fin_dia:
            siguiente = next((a for a in agenda if a[0] + _minutos(a[1]) > t), None)
            limite = min(siguiente[0], fin_dia) if siguiente else fin_dia
            if t + _minutos(10) > limite:
                if siguiente is None or siguiente[0] >= fin_dia:
                    break
                ini_fijo, dur_fijo, tipo = siguiente
                agenda.remove(siguiente)
                ini_fijo = max(ini_fijo, t)
                if tipo != "comida":
                    self._bloque_interno(ini_fijo, dur_fijo, tipo)
                t = ini_fijo + _minutos(dur_fijo) + _minutos(r.randint(0, 5))
                continue
            fin = min(t + _minutos(r.randint(20, 100)), limite)
            self._bloque_trabajo(t, fin)
            pausa = r.randint(12, 20) if r.random() < 0.15 else r.randint(0, 5)
            t = fin + _minutos(pausa)

    # ------------------------------------------------------------ bloques

    def _nuevo_bloque(self, ini, fin, exp_id, actividad, sin_rastro=False) -> BloqueGold:
        b = BloqueGold(f"b{len(self.bloques) + 1:04d}", ini, fin, exp_id, actividad, sin_rastro)
        self.bloques.append(b)
        return b

    def _bloque_interno(self, ini: datetime, dur: int, tipo: str) -> None:
        exp_id, titulo = cat.INTERNO[tipo]
        fin = ini + _minutos(dur)
        b = self._nuevo_bloque(ini, fin, exp_id, tipo)
        if tipo == "imputacion":
            self._evento(ini, fin, "navegador", "Edge", "Imputación de horas - Portal del despacho - Microsoft Edge", [], None, exp_id, b.id)
        else:
            asistentes = [cat.COMPANEROS[c] for c in ("jvarela", "mlopez", "pcastro")] if tipo == "comite" else []
            self._evento(ini, fin, "reunion", "Teams", titulo, asistentes, None, exp_id, b.id)

    def _bloque_trabajo(self, ini: datetime, fin: datetime) -> None:
        r = self.rng
        exp_id = r.choices(list(cat.CARGA), weights=list(cat.CARGA.values()))[0]
        exp = self.expedientes[exp_id]
        pl = cat.PLANTILLAS[exp_id]

        # Trabajo sin rastro digital: el sistema no puede verlo.
        if r.random() < 0.07:
            self._nuevo_bloque(ini, fin, exp_id, r.choice(["llamada telefónica (móvil)", "reunión presencial"]), sin_rastro=True)
            return

        dur = (fin - ini).total_seconds() / 60
        if dur >= 30 and r.random() < 0.18:
            dur_reunion = max(30, int(dur // 15) * 15)
            fin = ini + _minutos(dur_reunion)
            b = self._nuevo_bloque(ini, fin, exp_id, "reunión")
            if exp.equipo and r.random() < 0.25:
                titulo, asistentes = r.choice(cat.REUNIONES_AMBIGUAS), list(exp.equipo)
            else:
                titulo = r.choice(pl["reuniones"])
                asistentes = r.sample(exp.contactos, k=1) + (list(exp.equipo[:1]) if r.random() < 0.5 else [])
            self._evento(ini, fin, "reunion", "Teams", titulo, asistentes, None, exp_id, b.id)
            return

        b = self._nuevo_bloque(ini, fin, exp_id, "trabajo")
        cur = ini
        while cur < fin - _minutos(1):
            x = r.random()
            if x < 0.10:
                cur = self._interrupcion(cur, fin, exp_id, b.id)
            elif x < 0.22:
                app, titulo = r.choice(cat.GENERICOS)
                cur = self._evento(cur, min(fin, cur + _minutos(r.randint(1, 3))), "generico", app, titulo, [], None, exp_id, b.id)
            else:
                cur = self._actividad(cur, fin, exp, pl, b.id)
            if r.random() < 0.3:
                cur += _minutos(1)

    # ------------------------------------------------------------ eventos

    def _actividad(self, cur, fin, exp: Expediente, pl: dict, bloque: str) -> datetime:
        r = self.rng
        tipo = r.choices(["documento", "correo", "pdf", "navegador", "llamada"], weights=[35, 25, 15, 15, 10])[0]
        if tipo == "documento":
            fichero = r.choice(pl["docs"])
            if fichero.startswith(NO_INFORMATIVOS):
                ruta = RUTA_DESCARGAS if r.random() < 0.5 else RUTA_EXPEDIENTES
            else:
                ruta = RUTA_EXPEDIENTES if r.random() < 0.85 else RUTA_ESCRITORIO
            app = "Excel" if fichero.endswith(".xlsx") else "Word"
            return self._evento(cur, min(fin, cur + _minutos(r.randint(8, 35))), "documento", app,
                                f"{fichero} - {app}", [], ruta.format(carpeta=exp.carpeta, fichero=fichero), exp.id, bloque)
        if tipo == "pdf":
            fichero = r.choice(pl["pdfs"])
            ruta = RUTA_EXPEDIENTES if r.random() < 0.6 else RUTA_DESCARGAS
            return self._evento(cur, min(fin, cur + _minutos(r.randint(5, 20))), "pdf", "Acrobat",
                                f"{fichero} - Adobe Acrobat", [], ruta.format(carpeta=exp.carpeta, fichero=fichero), exp.id, bloque)
        if tipo == "navegador":
            q = r.choice(pl["busquedas"])
            return self._evento(cur, min(fin, cur + _minutos(r.randint(4, 15))), "navegador", "Edge",
                                f"{q} - Aranzadi Instituciones - Microsoft Edge", [], None, exp.id, bloque)
        if tipo == "llamada":
            contacto = r.choice(exp.contactos)
            return self._evento(cur, min(fin, cur + _minutos(r.randint(10, 25))), "llamada", "Teams",
                                f"Llamada de Teams con {contacto.split('@')[0]}", [contacto], None, exp.id, bloque)
        return self._correo(cur, fin, exp, pl, bloque)

    def _correo(self, cur, fin, exp: Expediente, pl: dict, bloque: str, maximo: int = 8) -> datetime:
        r = self.rng
        dur = _minutos(r.randint(1, maximo))
        if exp.equipo and r.random() < 0.2:
            asunto = r.choice(cat.CORREOS_AMBIGUOS)
            participantes = [r.choice(exp.equipo)]
        else:
            asunto = r.choice(pl["correos"])
            if r.random() < 0.25:
                asunto = f"[Ref. {exp.id[4:]}] {asunto}"
            participantes = [r.choice(exp.contactos)]
            if exp.equipo and r.random() < 0.3:
                participantes.append(exp.equipo[0])
        tipo = "correo_enviado" if r.random() < 0.45 else "correo_recibido"
        return self._evento(cur, min(fin, cur + dur), tipo, "Outlook", asunto, participantes, None, exp.id, bloque)

    def _interrupcion(self, cur, fin, exp_actual: str, bloque: str) -> datetime:
        """Correo corto de otro asunto que interrumpe el bloque (se imputa al bloque)."""
        r = self.rng
        if r.random() < 0.25:
            return self._evento(cur, min(fin, cur + _minutos(r.randint(1, 3))), "correo_recibido", "Outlook",
                                r.choice(cat.INTERNO["correos"]), [cat.COMPANEROS["secretaria"]], None, "INT-GEST", bloque)
        otro = r.choice([e for e in cat.CARGA if e != exp_actual])
        return self._correo(cur, fin, self.expedientes[otro], cat.PLANTILLAS[otro], bloque, maximo=3)

    def _evento(self, ini, fin, tipo, app, titulo, participantes, ruta, exp_id, bloque) -> datetime:
        if fin <= ini:
            return ini
        ev = Evento(
            id=f"ev{len(self.eventos) + 1:05d}", inicio=ini, fin=fin, tipo=tipo, app=app, titulo=titulo,
            participantes=list(participantes), ruta=ruta, gold_expediente=exp_id, gold_bloque=bloque,
        )
        ev.dificultad = self._dificultad(ev)
        self.eventos.append(ev)
        return fin

    # ------------------------------------------------------------ anotación

    def _dificultad(self, ev: Evento) -> str:
        """Lo difícil que es el evento *en sí mismo* (independiente del modelo).

        * facil: contiene el número de expediente, la carpeta o un contacto/dominio
          que solo pertenece a ese expediente.
        * media: hay pistas pero ambiguas (cliente con varios expedientes, palabras clave).
        * dificil: no hay pistas útiles (ventanas genéricas, correos internos vagos...).
        """
        exp = self.expedientes[ev.gold_expediente]
        txt = ev.texto().lower()
        if exp.id[4:] in txt or (exp.carpeta and exp.carpeta.lower() in txt):
            return "facil"
        pista_ambigua = False
        for p in ev.participantes:
            exps = self._contacto_exps.get(p) or self._dominio_exps.get(p.split("@")[-1], set())
            if exps == {exp.id}:
                return "facil"
            if exp.id in exps:
                pista_ambigua = True
        if pista_ambigua:
            return "media"
        terminos = [exp.cliente.split()[0], exp.contraparte or "", *exp.palabras_clave]
        if any(t and t.lower() in txt for t in terminos):
            return "media"
        return "dificil"


def generar_dataset(carpeta: Path, semilla: int = 42, dias: int = 10) -> dict:
    return Generador(semilla=semilla, dias=dias).guardar(carpeta)
