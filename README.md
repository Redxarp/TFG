# Imputación automática de horas — PoC

Prueba de concepto del TFG **«Sistema inteligente para la imputación automática de horas en despachos
profesionales»** (Universidade da Coruña, en colaboración con Vento).

El sistema toma la traza de actividad digital de un abogado (documentos, correos, reuniones, ventanas),
la agrupa en bloques de tiempo y **propone a qué expediente imputar cada bloque, con una explicación**,
para que el abogado lo valide en un clic.

> ⚠️ Todos los datos son **sintéticos**: empresas, personas y dominios inventados (`.example`).

## Puesta en marcha

```bash
python -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -e ".[dev,ui]"

imputacion generar          # crea data/ (10 días laborables de una asociada senior)
imputacion experimento      # compara los modos del motor → results/informe.md
streamlit run app/validacion.py   # interfaz de validación
pytest                      # tests
```

Para probar la capa LLM con los bloques dudosos:

```bash
pip install -e ".[llm]"
export ANTHROPIC_API_KEY=...                  # Claude
imputacion experimento --llm anthropic
# o un modelo local con Ollama (lo más adecuado para datos confidenciales):
export OPENAI_BASE_URL=http://localhost:11434/v1 IMPUTACION_LLM_MODELO=llama3.1:8b
imputacion experimento --llm openai
```

## Cómo funciona

1. **Puntuar cada evento** con tres capas de evidencia, combinadas con un OR ruidoso:
   - **Reglas**: carpeta del expediente, referencia `2026-0142`, contactos y dominio del cliente,
     compañeros asignados, nombres del cliente o la contraparte, palabras clave.
   - **Similitud semántica**: TF-IDF de caracteres y palabras contra la ficha del expediente.
   - **Historial**: lo aprendido de los bloques ya validados (documentos, interlocutores, títulos).
2. **Sesionizar** por huecos de inactividad (más de 10 min) y reuniones.
3. **Contexto**: si una pista es débil o hay empate, pesa el último expediente claro de la sesión.
4. **Segmentar**: absorber interrupciones breves, heredar el contexto en ventanas genéricas y agrupar.
5. **Agregar** cada bloque y obtener expediente, confianza, alternativas, explicación, descripción
   facturable y horas en unidades de 0,1 h.
   La confianza baja si el segundo candidato está cerca, para que los empates nunca salgan como seguros.
6. *(Opcional)* **LLM** solo para bloques de confianza baja, con correos seudonimizados.

## Estructura

```
src/imputacion/
  modelos.py            Expediente, Evento, BloquePropuesto...
  sintetico/            catálogo ficticio + generador de trazas con verdad de referencia
  motor/                reglas, semántico, historial, segmentación, LLM, descripciones
  evaluacion.py         métricas (minuto, bloque, top-3, curva de confianza, dificultad)
  cli.py                comandos `imputacion generar | experimento`
app/validacion.py       interfaz Streamlit
docs/                   arquitectura objetivo · métricas, fallos y riesgos
data/  results/         dataset y resultados generados
```

## Resultados actuales

Ver [`results/informe.md`](results/informe.md) y [`docs/metricas_y_riesgos.md`](docs/metricas_y_riesgos.md).
En resumen, con el modo híbrido sobre 5 datasets la precisión es de ~98 % de los minutos propuestos y
la exactitud global de ~88 % (v0.2, tras la primera iteración de análisis de errores). El límite principal es el trabajo sin rastro digital. Son cifras
**optimistas** por ser datos sintéticos: el documento de riesgos explica por qué y cómo validarlas
con datos reales.
