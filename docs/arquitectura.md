# Arquitectura objetivo (borrador v0.1)

## Cómo lo resuelve el mercado

| Herramienta | Enfoque | Qué tomamos |
|---|---|---|
| [Laurel](https://laurel.ai) | Captura en segundo plano integrada con Office, correo, navegador y videollamadas; IA generativa para crear las entradas. Orientado a grandes despachos | Integración profunda con M365 y propuesta de entradas listas para facturar |
| [Timely](https://timely.com) | Rastreador local «Memory» + AutoSheet, que redacta la hoja de horas para que el usuario la revise y la envíe | Línea temporal privada y revisión en un clic |
| [Clockk](https://clockk.com) | Registro automático de la actividad del ordenador; pensado para cambiar de cliente varias veces por hora | Asumir multitarea fragmentada |
| [ActivityWatch](https://activitywatch.net) | Código abierto y local: watchers de ventana activa, inactividad y navegador, con API REST local | Base para el agente de captura sin reinventarlo |

Todas siguen el mismo patrón: **captura pasiva → línea temporal → sugerencia → revisión humana**.
Nuestra aportación es adaptarlo a Microsoft 365, a la confidencialidad de un despacho español y al
catálogo de expedientes de Vento, con explicaciones de cada propuesta.

## Componentes

```
 PC del abogado                     Microsoft 365
 ┌─────────────────┐                ┌──────────────────────────┐
 │ Agente captura  │                │ Correo, calendario,      │
 │ (ActivityWatch) │                │ Teams, OneDrive/SharePoint│
 └────────┬────────┘                └────────────┬─────────────┘
          │ HTTPS/JSON                           │ Microsoft Graph (OAuth, Entra ID)
          ▼                                      ▼
 ┌────────────────────── Backend (infraestructura de Vento) ───────────────────────┐
 │  API (FastAPI)  →  Motor de imputación  →  PostgreSQL + pgvector               │
 │                    reglas · semántico · historial · LLM (dudosos)               │
 └───────────┬───────────────────────────────────────────────┬─────────────────────┘
             │ REST                                          │ API o CSV
             ▼                                               ▼
   Web de validación (React / pestaña Teams)         Software de facturación
```

## Tecnologías

| Capa | PoC (ahora) | Producto |
|---|---|---|
| Captura | Dataset sintético (JSON) | ActivityWatch o agente propio + Microsoft Graph (`msal`) |
| Motor | Python: reglas + TF-IDF + historial + LLM opcional | Igual, con embeddings neuronales (`sentence-transformers`) |
| API | — | FastAPI |
| Datos | Ficheros JSON | PostgreSQL + pgvector |
| LLM | Claude / OpenAI / Ollama (con datos sintéticos) | Modelo local (Ollama) o Azure OpenAI en el tenant de Vento |
| Interfaz | Streamlit | React + TypeScript, integrable en Teams |
| Calidad / despliegue | pytest, GitHub Actions | + Docker / docker-compose |

## Principios de diseño

1. **Propone, no decide.** Siempre valida una persona.
2. **Explicable.** Cada propuesta dice por qué.
3. **Minimización.** Metadatos (títulos, remitentes, rutas), no contenidos.
4. **De lo barato a lo caro.** Primero reglas, luego similitud y el LLM solo para lo dudoso.
5. **Aprende de las correcciones.** Cada validación alimenta el historial.

## Pendiente de confirmar con Vento (reunión del jueves 26/11)

- Software de gestión de expedientes y facturación (¿API?) y granularidad de imputación (¿0,1 h?).
- Cómo se identifica un expediente en correos y documentos (códigos, carpetas, gestor documental).
- Sistema operativo de los equipos e infraestructura (on-premise / Azure).
- Qué LLM se puede usar con datos reales y qué es línea roja en privacidad.
- Tratamiento del tiempo no facturable y de las interrupciones cortas.
- Posibilidad de un piloto en modo sombra con datos reales (anonimizados).
