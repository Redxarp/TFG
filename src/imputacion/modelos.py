"""Modelos de dominio: expedientes, eventos de actividad y bloques propuestos."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path


@dataclass
class Expediente:
    """Un asunto/expediente del despacho al que se puede imputar tiempo."""

    id: str
    cliente: str
    asunto: str
    materia: str
    facturable: bool = True
    contraparte: str | None = None
    dominio_cliente: str | None = None  # p. ej. "riasaltas.example"
    carpeta: str | None = None  # nombre de la carpeta del expediente en OneDrive/SharePoint
    contactos: list[str] = field(default_factory=list)  # correos de contacto conocidos del cliente
    equipo: list[str] = field(default_factory=list)  # correos de compañeros del despacho asignados
    palabras_clave: list[str] = field(default_factory=list)

    def texto_perfil(self) -> str:
        """Texto que describe el expediente (se usa para la similitud semántica)."""
        partes = [self.cliente, self.asunto, self.materia, self.contraparte or "", self.carpeta or ""]
        partes += self.palabras_clave
        return " ".join(p for p in partes if p)


@dataclass
class Evento:
    """Una señal de actividad capturada (ventana, correo, reunión, documento...).

    Los campos ``gold_*`` solo existen en el dataset sintético: son la verdad
    de referencia con la que medimos el acierto del sistema.
    """

    id: str
    inicio: datetime
    fin: datetime
    tipo: str  # correo_recibido | correo_enviado | reunion | llamada | documento | navegador | pdf | generico
    app: str
    titulo: str
    participantes: list[str] = field(default_factory=list)
    ruta: str | None = None
    gold_expediente: str | None = None
    gold_bloque: str | None = None
    dificultad: str | None = None  # facil | media | dificil (solo sintético)

    @property
    def minutos(self) -> float:
        return (self.fin - self.inicio).total_seconds() / 60

    def texto(self) -> str:
        """Texto observable del evento (lo que vería el sistema en producción)."""
        return " ".join(p for p in [self.titulo, self.ruta or "", " ".join(self.participantes)] if p)

    def to_dict(self) -> dict:
        d = asdict(self)
        d["inicio"] = self.inicio.isoformat()
        d["fin"] = self.fin.isoformat()
        return d

    @classmethod
    def from_dict(cls, d: dict) -> "Evento":
        d = dict(d)
        d["inicio"] = datetime.fromisoformat(d["inicio"])
        d["fin"] = datetime.fromisoformat(d["fin"])
        return cls(**d)


@dataclass
class BloqueGold:
    """Bloque de trabajo real del abogado (verdad de referencia del sintético)."""

    id: str
    inicio: datetime
    fin: datetime
    expediente: str
    actividad: str
    sin_rastro: bool = False  # trabajo sin huella digital (llamada al móvil, reunión presencial...)

    @property
    def minutos(self) -> float:
        return (self.fin - self.inicio).total_seconds() / 60

    def to_dict(self) -> dict:
        d = asdict(self)
        d["inicio"] = self.inicio.isoformat()
        d["fin"] = self.fin.isoformat()
        return d

    @classmethod
    def from_dict(cls, d: dict) -> "BloqueGold":
        d = dict(d)
        d["inicio"] = datetime.fromisoformat(d["inicio"])
        d["fin"] = datetime.fromisoformat(d["fin"])
        return cls(**d)


@dataclass
class Evidencia:
    """Una razón concreta por la que un evento apunta a un expediente."""

    expediente: str
    peso: float
    motivo: str
    fuente: str  # reglas | semantico | historial | llm


@dataclass
class BloquePropuesto:
    """Propuesta de imputación que se presenta al abogado para validar."""

    id: str
    inicio: datetime
    fin: datetime
    expediente: str | None
    confianza: float
    alternativas: list[tuple[str, float]]
    explicacion: list[str]
    descripcion: str
    eventos: list[str]
    estado: str = "propuesto"  # propuesto | revisar | sin_evidencia
    fuente: str = "motor"

    @property
    def minutos(self) -> float:
        return (self.fin - self.inicio).total_seconds() / 60

    @property
    def horas_facturables(self) -> float:
        """Duración redondeada al alza a unidades de 0,1 h (6 min), práctica habitual."""
        import math

        return math.ceil(round(self.minutos, 6) / 6) / 10

    def to_dict(self) -> dict:
        d = asdict(self)
        d["inicio"] = self.inicio.isoformat()
        d["fin"] = self.fin.isoformat()
        d["minutos"] = round(self.minutos, 1)
        d["horas_facturables"] = self.horas_facturables
        return d


# ---------------------------------------------------------------- E/S de ficheros


def cargar_expedientes(ruta: Path) -> list[Expediente]:
    return [Expediente(**d) for d in json.loads(Path(ruta).read_text(encoding="utf-8"))]


def cargar_eventos(ruta: Path) -> list[Evento]:
    with open(ruta, encoding="utf-8") as f:
        return [Evento.from_dict(json.loads(linea)) for linea in f if linea.strip()]


def cargar_bloques_gold(ruta: Path) -> list[BloqueGold]:
    return [BloqueGold.from_dict(d) for d in json.loads(Path(ruta).read_text(encoding="utf-8"))]
