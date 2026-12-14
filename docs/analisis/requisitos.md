# Análisis: requisitos y casos de uso

Versión 1 · 14/12/2026 · Iteración 1

Este documento fija **qué tiene que hacer el sistema** (requisitos funcionales), **con qué
condiciones** (requisitos no funcionales) y **cómo lo usa cada actor** (casos de uso). Cada requisito
indica de dónde sale:

- **AP**: el anteproyecto (28/11/2026), con el número de objetivo.
- **V**: la reunión con Vento (26/11/2026), ver `docs/reunion_vento_2026-11-26.md`.
- **PoC**: lo aprendido en la prueba de concepto, ver `docs/metricas_y_riesgos.md`.

La prioridad sigue el método MoSCoW, adaptado al plazo de defensa (finales de febrero de 2027):

- **Debe**: imprescindible para el TFG.
- **Debería**: importante, pero el sistema funciona sin ello.
- **Podría**: solo si sobra tiempo.
- **No**: queda fuera de alcance y se cita como trabajo futuro.

## 1. Actores

| Actor | Tipo | Descripción |
|---|---|---|
| Abogado | Persona | Usuario principal. Revisa y valida sus propuestas de imputación. Solo ve su propia actividad |
| Administrador | Persona | Persona de IT del despacho. Configura las fuentes de datos, el catálogo de expedientes y los usuarios |
| Microsoft 365 | Sistema externo | Fuente de correo, calendario y archivos, a través de Microsoft Graph |
| Agente de captura | Sistema propio | Programa ligero en el equipo del abogado: aplicación activa, título de ventana e inactividad |
| Sistema de gestión del despacho | Sistema externo | Fuente del catálogo de expedientes y destino de las imputaciones validadas |
| Modelo de lenguaje (LLM) | Sistema externo | Modelo en un servidor del despacho. Solo recibe bloques dudosos y seudonimizados |

## 2. Requisitos funcionales

### Captura de actividad

| Id | Requisito | Prioridad | Origen |
|---|---|---|---|
| RF-01 | Obtener de Microsoft 365 los **metadatos** del correo enviado y recibido: fecha, asunto, remitente y destinatarios. Nunca el cuerpo | Debe | AP-4 |
| RF-02 | Obtener los eventos del calendario (reuniones y llamadas de Teams): inicio, fin, título y asistentes | Debe | AP-4 |
| RF-03 | Obtener la actividad sobre documentos de OneDrive y SharePoint: nombre, ruta y fecha de modificación | Debería | AP-4 |
| RF-04 | Registrar desde el agente la aplicación activa, el título de la ventana y los periodos de inactividad | Debe | AP-4, V |
| RF-05 | Convertir la actividad de todas las fuentes a un **formato común de evento** | Debe | PoC |
| RF-06 | Permitir el funcionamiento con **fuentes simuladas** con el mismo formato que las reales, para desarrollo y evaluación | Debe | AP, riesgo del tenant |

### Catálogo de expedientes

| Id | Requisito | Prioridad | Origen |
|---|---|---|---|
| RF-07 | Importar el catálogo de expedientes con sus campos: id, cliente, asunto, área, materia, responsable, contrario, notas y oficina | Debe | V |
| RF-08 | Distinguir los **expedientes internos** (no facturables) de los de cliente | Debe | V, PoC |
| RF-09 | Asociar a cada expediente sus contactos conocidos, su equipo y su carpeta | Debería | PoC |

### Propuesta de imputación

| Id | Requisito | Prioridad | Origen |
|---|---|---|---|
| RF-10 | Agrupar la actividad de cada día en **bloques de trabajo**, cortando por inactividad y reuniones y absorbiendo interrupciones breves | Debe | AP-2, PoC |
| RF-11 | Proponer para cada bloque un **expediente**, unas **horas** (redondeadas a la unidad configurada) y un **motivo** (descripción facturable) | Debe | AP-3, V |
| RF-12 | Acompañar cada propuesta de una **explicación** con las pistas que la justifican | Debe | AP-3 |
| RF-13 | Calcular para cada propuesta una **confianza** a partir de las evidencias del motor (no de lo que declare el LLM) y marcar como «revisar» las de confianza baja | Debe | AP-3, PoC |
| RF-14 | Ofrecer hasta 3 expedientes alternativos por bloque | Debería | PoC |
| RF-15 | Consultar al LLM **solo los bloques dudosos**, con los datos seudonimizados. El LLM puede cambiar una propuesta, pero no borrarla ni inventar un expediente | Debe | AP-3, PoC |
| RF-16 | Generar el motivo solo con hechos presentes en los eventos (tipo de actividad, documento, papel del interlocutor) | Debería | PoC |

### Validación

| Id | Requisito | Prioridad | Origen |
|---|---|---|---|
| RF-17 | Mostrar al abogado su día como una línea temporal de bloques propuestos, con su estado (seguro, revisar, sin evidencia) | Debe | AP-5 |
| RF-18 | Aceptar una propuesta, o todas las seguras del día, con un clic | Debe | AP-5 |
| RF-19 | Corregir el expediente, las horas o el motivo de un bloque | Debe | AP-5 |
| RF-20 | Dividir un bloque en dos o unir dos bloques contiguos | Debería | PoC |
| RF-21 | **Añadir a mano** tiempo sin rastro digital (llamadas al móvil, reuniones presenciales) | Debe | V, PoC |
| RF-22 | Permitir correcciones durante **15 días** después de la fecha imputada | Debería | V |
| RF-23 | **Avisar** cuando las horas validadas de un día no lleguen al mínimo configurado (6 h por defecto) | Debería | V |

### Salida y aprendizaje

| Id | Requisito | Prioridad | Origen |
|---|---|---|---|
| RF-24 | Exportar las imputaciones validadas en el formato del despacho: fecha, expediente, horas y motivo (CSV o API) | Debe | V |
| RF-25 | Usar las validaciones y correcciones como **historial** para mejorar las siguientes propuestas | Debe | AP (descripción, objetivo 3) |
| RF-26 | Mostrar al abogado el total imputado por expediente en un periodo | Podría | V |

### Evaluación

| Id | Requisito | Prioridad | Origen |
|---|---|---|---|
| RF-27 | Evaluar el motor sobre conjuntos de datos sintéticos con verdad de referencia: cobertura, precisión, exactitud global, acierto por bloque, curva de confianza y carga de revisión | Debe | AP-6 |
| RF-28 | Generar conjuntos de prueba con un generador **independiente** del motor y congelarlos antes de evaluar | Debe | AP-6, PoC |

## 3. Requisitos no funcionales

| Id | Categoría | Requisito | Prioridad | Origen |
|---|---|---|---|---|
| RNF-01 | Privacidad | Tratar **solo metadatos**: nunca el cuerpo de correos ni el contenido de documentos | Debe | AP |
| RNF-02 | Privacidad | El agente **nunca registra pulsaciones de teclado** ni capturas de pantalla | Debe | V |
| RNF-03 | Privacidad | La actividad capturada solo la ve el propio abogado. El resto del despacho solo ve las horas validadas | Debe | AP, V |
| RNF-04 | Privacidad | Los datos que lleguen al LLM se **seudonimizan** (personas), y se deshace en local | Debe | PoC |
| RNF-05 | Privacidad | El LLM se ejecuta en infraestructura del despacho. No se envían datos a servicios externos | Debe | AP |
| RNF-06 | Privacidad | La actividad en bruto se borra pasado el plazo de corrección más un margen configurable | Debería | RGPD (minimización) |
| RNF-07 | Seguridad | Autenticación con la cuenta del despacho (Microsoft Entra ID) | Debería | AP-4 |
| RNF-08 | Seguridad | Permisos de Microsoft Graph **mínimos y de solo lectura** | Debe | AP-4 |
| RNF-09 | Rendimiento | El agente debe ser ligero (poca CPU y memoria) por las limitaciones de los equipos | Debe | V |
| RNF-10 | Rendimiento | Las propuestas de un día completo están listas en menos de 1 minuto sin LLM, y en menos de 5 minutos con él | Debería | PoC |
| RNF-11 | Usabilidad | Revisar un día completo lleva al abogado **menos de 3 minutos** de media | Debería | AP-5 |
| RNF-12 | Explicabilidad | Toda propuesta muestra su origen (motor o LLM) y sus pistas | Debe | AP-3 |
| RNF-13 | Mantenibilidad | Pruebas automáticas e integración continua en cada cambio | Debe | AP (método) |
| RNF-14 | Reproducibilidad | Los experimentos son deterministas para una misma semilla y quedan versionados | Debe | PoC |
| RNF-15 | Portabilidad | El backend se despliega con contenedores (Docker) | Debería | AP |

## 4. Casos de uso

```mermaid
flowchart LR
    A([Abogado]) --- CU1[CU-01 Revisar su día]
    A --- CU2[CU-02 Corregir un bloque]
    A --- CU3[CU-03 Añadir tiempo sin rastro]
    A --- CU4[CU-04 Exportar imputaciones]
    A --- CU8[CU-08 Recibir aviso de día incompleto]
    AD([Administrador]) --- CU5[CU-05 Configurar fuentes de actividad]
    AD --- CU6[CU-06 Sincronizar catálogo de expedientes]
    S([Sistema]) --- CU7[CU-07 Generar propuestas del día]
    CU7 -. usa .- M365([Microsoft 365])
    CU7 -. usa .- AG([Agente de captura])
    CU7 -. usa .- LLM([LLM del despacho])
    CU2 -. alimenta .- CU7
```

| Id | Caso de uso | Actor | Requisitos |
|---|---|---|---|
| CU-01 | Revisar su día | Abogado | RF-12, RF-13, RF-17, RF-18 |
| CU-02 | Corregir un bloque | Abogado | RF-19, RF-20, RF-22, RF-25 |
| CU-03 | Añadir tiempo sin rastro | Abogado | RF-21 |
| CU-04 | Exportar imputaciones | Abogado | RF-24 |
| CU-05 | Configurar fuentes de actividad | Administrador | RF-01–RF-06, RNF-07, RNF-08 |
| CU-06 | Sincronizar catálogo de expedientes | Administrador | RF-07–RF-09 |
| CU-07 | Generar propuestas del día | Sistema | RF-05, RF-10–RF-16 |
| CU-08 | Recibir aviso de día incompleto | Abogado | RF-23 |

### CU-01 · Revisar su día

- **Actor:** abogado.
- **Precondición:** el sistema ya ha generado las propuestas del día (CU-07).
- **Flujo principal:**
  1. El abogado abre la web y elige un día. Por defecto se muestra el día anterior.
  2. El sistema muestra los bloques del día con su hora, duración, expediente, motivo, confianza y estado.
  3. El abogado pulsa «aceptar todas las seguras».
  4. El sistema marca esos bloques como validados y deja a la vista los de estado «revisar».
  5. Para cada bloque pendiente, el abogado consulta la explicación y lo acepta o lo corrige (CU-02).
  6. Cuando no quedan pendientes, el sistema muestra el total de horas validadas del día.
- **Flujos alternativos:**
  - 3a. No hay bloques seguros: el abogado revisa uno a uno.
  - 6a. El total no llega al mínimo diario: el sistema lo indica (CU-08) y ofrece añadir tiempo a mano (CU-03).
- **Postcondición:** las imputaciones del día quedan validadas y disponibles para exportar.

### CU-02 · Corregir un bloque

- **Actor:** abogado.
- **Precondición:** el bloque pertenece a los últimos 15 días.
- **Flujo principal:**
  1. El abogado abre un bloque.
  2. Cambia el expediente (desde las alternativas o el catálogo completo), las horas o el motivo.
  3. Confirma.
  4. El sistema guarda la corrección como validada y la incorpora al historial de aprendizaje.
- **Flujos alternativos:**
  - 2a. El bloque mezcla dos asuntos: el abogado lo divide en dos y asigna cada parte.
  - 1a. El bloque tiene más de 15 días: el sistema no permite modificarlo.
- **Postcondición:** las siguientes propuestas tienen en cuenta la corrección.

### CU-07 · Generar propuestas del día

- **Actor:** sistema (proceso programado).
- **Flujo principal:**
  1. Recoge la actividad del día de cada fuente activa y la convierte a eventos.
  2. Puntúa cada evento contra los expedientes con reglas, similitud de texto e historial.
  3. Agrupa los eventos en bloques y calcula expediente, confianza, alternativas, explicación y motivo.
  4. Envía al LLM, seudonimizados, solo los bloques con confianza baja, y aplica sus respuestas válidas.
  5. Guarda las propuestas para que el abogado las revise.
- **Flujos alternativos:**
  - 1a. Una fuente no responde: continúa con las demás y lo registra.
  - 4a. El LLM no está disponible o responde algo no válido: se mantiene la propuesta del motor.

## 5. Fuera de alcance

Se citan en la memoria como trabajo futuro:

- **Imputación por voz** (idea de Vento).
- **Integración con Copilot** de Microsoft 365.
- La **facturación**, el control de conflictos de intereses y los presupuestos, que ya cubre el sistema de gestión del despacho.
- La **validación con datos reales** de un despacho. El anteproyecto fija la evaluación con datos sintéticos.
