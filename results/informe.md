# Resultados del experimento

Historial = semana 1 (validada por la abogada). Evaluación = semana 2.

## Comparativa de modos (semilla principal)

| Modo | Cobertura | Precisión (min) | Exactitud global | Acierto bloques | Acierto top-3 | Bloques a revisar |
|---|---|---|---|---|---|---|
| reglas | 91.1% | 96.2% | 87.6% | 86.7% | 91.1% | 5 |
| semantico | 90.3% | 87.3% | 78.8% | 79.5% | 81.8% | 5 |
| hibrido | 91.2% | 94.5% | 86.2% | 85.1% | 89.4% | 4 |
| hibrido+historial | 91.2% | 98.2% | 89.6% | 88.9% | 91.1% | 1 |

Techo teórico de cobertura (minutos con rastro digital): **91.4%**. El resto es trabajo sin huella (llamadas al móvil, reuniones presenciales) que el sistema no puede ver.

## Robustez (5 datasets con semillas distintas, media ± desviación)

| Modo | cobertura | precision_minutos | exactitud_global | acierto_bloques | acierto_top3 |
|---|---|---|---|---|---|
| reglas | 90.4 ± 4.4 | 96.1 ± 1.7 | 86.8 ± 3.8 | 87.0 ± 4.1 | 89.6 ± 4.8 |
| semantico | 86.9 ± 2.4 | 85.7 ± 2.5 | 74.4 ± 2.9 | 78.8 ± 4.6 | 83.9 ± 3.9 |
| hibrido | 90.4 ± 4.4 | 96.5 ± 1.6 | 87.2 ± 4.6 | 85.6 ± 4.4 | 88.9 ± 5.3 |
| hibrido+historial | 92.3 ± 5.4 | 95.1 ± 3.2 | 87.7 ± 4.4 | 84.8 ± 5.7 | 89.5 ± 5.7 |

## Acierto por dificultad del evento (hibrido+historial)

| Dificultad | Acierto | Eventos |
|---|---|---|
| dificil | 93.5% | 46 |
| facil | 96.0% | 101 |
| media | 97.0% | 33 |

## Curva confianza → precisión (hibrido+historial)

Si solo se auto-aceptan los bloques con confianza ≥ umbral:

| Umbral | Cobertura | Precisión |
|---|---|---|
| 0.0 | 91.2% | 98.2% |
| 0.3 | 91.2% | 98.2% |
| 0.4 | 91.2% | 98.2% |
| 0.5 | 90.7% | 98.8% |
| 0.6 | 90.7% | 98.8% |
| 0.7 | 86.9% | 99.3% |
| 0.8 | 62.5% | 99.4% |
| 0.9 | 19.8% | 99.0% |

## Confusiones más frecuentes (hibrido+historial)

- EXP-2026-0133 → propuesto EXP-2026-0165 (1)
- EXP-2026-0142 → propuesto EXP-2026-0157 (1)
- EXP-2026-0142 → propuesto EXP-2026-0120 (1)
- EXP-2026-0157 → propuesto EXP-2026-0142 (1)
- EXP-2026-0120 → propuesto EXP-2026-0157 (1)

## Errores más grandes (hibrido+historial)

- **2026-11-12T13:48** (13 min): real EXP-2026-0142, propuesto EXP-2026-0157 (confianza 0.425). Motivo: Texto similar a la ficha del expediente (similitud 0.23) (13 min)
- **2026-11-12T16:25** (13 min): real EXP-2026-0157, propuesto EXP-2026-0142 (confianza 0.652). Motivo: Interlocutor jfernandez@riasaltas.example, contacto de Conservas Rías Altas S.L. (comparte cliente con 1 expediente/s más) (13 min)
- **2026-11-11T08:58** (5 min): real EXP-2026-0133, propuesto EXP-2026-0165 (confianza 0.911). Motivo: Interlocutor finanzas@orzantech.example, contacto de Tecnologías Orzán S.L. (3 min)
- **2026-11-12T14:01** (5 min): real EXP-2026-0142, propuesto EXP-2026-0120 (confianza 0.738). Motivo: Interlocutor gerencia@textilmarinan.example, contacto de Textil Mariñán S.L. (3 min)
- **2026-11-13T17:25** (4 min): real EXP-2026-0120, propuesto EXP-2026-0157 (confianza 0.878). Motivo: Contiene la referencia 2026-0157 (3 min)
