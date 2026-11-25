# Resultados del experimento

Historial = semana 1 (validada por la abogada). Evaluación = semana 2.

## Comparativa de modos (semilla principal)

| Modo | Cobertura | Precisión (min) | Exactitud global | Acierto bloques | Acierto top-3 | Bloques a revisar |
|---|---|---|---|---|---|---|
| reglas | 91.2% | 95.5% | 87.0% | 88.4% | 93.0% | 6 |
| semantico | 90.2% | 86.0% | 77.6% | 77.3% | 84.1% | 9 |
| hibrido | 91.2% | 95.4% | 87.0% | 88.4% | 90.7% | 5 |
| hibrido+historial | 91.2% | 97.5% | 88.9% | 88.9% | 88.9% | 8 |
| hibrido+llm | 91.2% | 98.8% | 90.1% | 90.7% | 90.7% | 1 |
| solo-llm | 89.4% | 98.8% | 88.3% | 90.5% | 90.5% | 1 |

**LLM:** ollama · `qwen2.5:7b` · 0 llamadas nuevas (48 desde caché, 0 errores) · todas las respuestas salieron de la caché (sin tiempos).
Los modos con LLM solo se evalúan en la semilla principal (no en la tabla de robustez).

### hibrido+llm: cambios respecto al motor híbrido

- 2026-11-09T10:18 (75 min): motor EXP-2026-0157 → LLM EXP-2026-0142 · real EXP-2026-0142 · **arregla**

### hibrido+llm: ¿sirve la confianza que declara el LLM?

| Confianza declarada | Aciertos | Bloques |
|---|---|---|
| 0.60 | 3 | 4 |

### solo-llm: cambios respecto al motor híbrido

- 2026-11-09T09:31 (45 min): motor INT-GEST → LLM None · real INT-GEST · **estropea**
- 2026-11-09T10:18 (75 min): motor EXP-2026-0157 → LLM EXP-2026-0142 · real EXP-2026-0142 · **arregla**

### solo-llm: ¿sirve la confianza que declara el LLM?

| Confianza declarada | Aciertos | Bloques |
|---|---|---|
| 0.80 | 12 | 16 |
| 0.90 | 8 | 8 |
| 0.95 | 2 | 2 |
| 1.00 | 16 | 16 |
| sin respuesta válida | 0 | 1 |

Techo teórico de cobertura (minutos con rastro digital): **91.4%**. El resto es trabajo sin huella (llamadas al móvil, reuniones presenciales) que el sistema no puede ver.

## Robustez (5 datasets con semillas distintas, media ± desviación)

| Modo | cobertura | precision_minutos | exactitud_global | acierto_bloques | acierto_top3 |
|---|---|---|---|---|---|
| reglas | 90.4 ± 4.4 | 94.4 ± 1.5 | 85.3 ± 4.0 | 91.4 ± 2.5 | 94.2 ± 2.7 |
| semantico | 86.9 ± 2.4 | 87.4 ± 1.6 | 76.0 ± 3.1 | 82.2 ± 3.3 | 88.6 ± 1.8 |
| hibrido | 90.4 ± 4.4 | 98.0 ± 1.1 | 88.5 ± 4.0 | 92.2 ± 1.6 | 93.9 ± 2.5 |
| hibrido+historial | 92.3 ± 5.5 | 96.7 ± 2.1 | 89.2 ± 4.4 | 91.1 ± 2.4 | 93.2 ± 1.8 |

## Acierto por dificultad del evento (hibrido+historial)

| Dificultad | Acierto | Eventos |
|---|---|---|
| dificil | 91.3% | 46 |
| facil | 96.0% | 101 |
| media | 100.0% | 33 |

## Curva confianza → precisión (hibrido+historial)

Si solo se auto-aceptan los bloques con confianza ≥ umbral:

| Umbral | Cobertura | Precisión |
|---|---|---|
| 0.0 | 91.2% | 97.5% |
| 0.3 | 83.7% | 99.3% |
| 0.4 | 82.8% | 99.3% |
| 0.5 | 82.6% | 99.6% |
| 0.6 | 82.6% | 99.6% |
| 0.7 | 81.5% | 99.5% |
| 0.8 | 81.5% | 99.5% |
| 0.9 | 62.4% | 99.4% |

## Confusiones más frecuentes (hibrido+historial)

- EXP-2026-0142 → propuesto EXP-2026-0171 (1)
- EXP-2026-0133 → propuesto EXP-2026-0165 (1)
- EXP-2026-0142 → propuesto EXP-2026-0157 (1)
- EXP-2026-0142 → propuesto EXP-2026-0120 (1)
- EXP-2026-0120 → propuesto EXP-2026-0157 (1)

## Errores más grandes (hibrido+historial)

- **2026-11-10T16:14** (29 min): real EXP-2026-0142, propuesto EXP-2026-0171 (confianza 0.158). Motivo: Contexto: continúa el trabajo de Grupo Hotelero Atlántico S.A. de los minutos anteriores (29 min)
- **2026-11-12T13:48** (13 min): real EXP-2026-0142, propuesto EXP-2026-0157 (confianza 0.015). Motivo: Texto similar a la ficha del expediente (similitud 0.23) (13 min)
- **2026-11-11T08:58** (5 min): real EXP-2026-0133, propuesto EXP-2026-0165 (confianza 0.911). Motivo: Interlocutor finanzas@orzantech.example, contacto de Tecnologías Orzán S.L. (3 min)
- **2026-11-12T14:01** (5 min): real EXP-2026-0142, propuesto EXP-2026-0120 (confianza 0.407). Motivo: Interlocutor gerencia@textilmarinan.example, contacto de Textil Mariñán S.L. (3 min)
- **2026-11-13T17:25** (4 min): real EXP-2026-0120, propuesto EXP-2026-0157 (confianza 0.942). Motivo: Contiene la referencia 2026-0157 (3 min)
