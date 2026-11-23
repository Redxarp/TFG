# Métricas, dónde falla el prototipo y riesgos

Documento de trabajo para el anteproyecto. Las cifras salen de `imputacion experimento`
(semana 1 como historial validado, semana 2 como evaluación). El detalle completo está en `results/informe.md`.

## 1. Cómo medimos la precisión

La imputación se factura por tiempo, así que la unidad principal es el **minuto**, no el evento.

| Métrica | Qué responde | Cómo se calcula |
|---|---|---|
| Cobertura | ¿Cuánto del tiempo trabajado llega a proponerse? | minutos con propuesta / minutos trabajados |
| Precisión (minutos) | Cuando propone, ¿acierta? | minutos bien imputados / minutos propuestos |
| Exactitud global | Resumen de las dos anteriores | minutos bien imputados / minutos trabajados |
| Acierto por bloque | ¿Qué verá el abogado? | bloques cuyo expediente coincide con el mayoritario real |
| Acierto top-3 | ¿Está la respuesta en el desplegable? | el real está entre las 3 alternativas |
| Curva confianza → precisión | ¿Podemos auto-aceptar? | precisión y cobertura de los bloques con confianza ≥ umbral |
| Bloques a revisar | Carga de trabajo del abogado | bloques con estado «revisar» o «sin evidencia» |
| Error facturable | ¿Se cuela tiempo interno como facturable? | minutos con facturable/no facturable cambiado |
| Acierto por dificultad | ¿Dónde están los límites? | eventos anotados como fácil/media/difícil |

Además se mide la **robustez**: el experimento se repite con 5 datasets generados con semillas
distintas y se da media ± desviación. Así se evita sacar conclusiones de una única muestra.

### Resultados actuales (dataset sintético, v0.2)

| Modo | Precisión (min) | Exactitud global | Acierto bloques |
|---|---|---|---|
| Reglas | 94,4 ± 1,5 % | 85,3 ± 4,0 % | 91,4 ± 2,5 % |
| Semántico | 87,4 ± 1,6 % | 76,0 ± 3,1 % | 82,2 ± 3,3 % |
| Híbrido | 98,0 ± 1,1 % | 88,5 ± 4,0 % | 92,2 ± 1,6 % |
| Híbrido + historial | 96,7 ± 2,1 % | 89,2 ± 4,4 % | 91,1 ± 2,4 % |

Lectura: el híbrido es el modo más preciso y estable. El historial aporta algo de cobertura y
exactitud, pero sigue sin mejorar de forma clara la precisión, porque cuenta dos veces la misma
pista: el mismo contacto pesa en las reglas y otra vez en el historial.

### Iteración 1: análisis de errores (23/11/2026)

Se revisaron uno a uno los bloques fallidos de la semana de prueba. Salieron cuatro causas:

| Causa | Ejemplo | Acción | Efecto (5 datasets, híbrido) |
|---|---|---|---|
| **Bug**: el nombre del despacho («vento» en `asouto@vento.example`) se tomaba como mención al cliente interno | Toda bandeja de entrada sumaba 0,35 a los expedientes internos | El nombre del despacho ya no puede ser alias de un cliente | Acierto en bloques 85,6 → 88,5 % |
| **Ignorar el contexto** cuando la pista es débil o hay empate | Llamada con el contacto compartido de Rías Altas entre dos bloques claros del 0157 → propuesta 0142 | Evidencia «de contexto» (peso 0,4) hacia el último expediente con evidencia fuerte de la sesión | Acierto en bloques 88,5 → 92,2 % y menor varianza (±4,7 → ±1,6) |
| **Confianza mal calibrada**: un 55/45 salía 🟢 | La llamada anterior, con confianza 0,65 | La confianza se multiplica por min(1, margen/0,3) | Precisión de lo auto-aceptado (umbral 0,6) 98,1 → 98,7 % con historial |
| **¿Error de la verdad?** Correo de 3 min de otro asunto al principio o final de un bloque | Correo de Orzán a las 08:58 antes de trabajar en Ferreiro | Ninguna: depende de la política del despacho | Pregunta para Vento |

El contexto tiene un coste conocido: cuando el abogado *cambia* de asunto y la primera señal del
nuevo es débil, el contexto le arrastra al anterior (bloque del 10/11 a las 16:14). Gracias a la
calibración ese bloque sale 🟠 con confianza 0,16 y el abogado lo ve. Tras la iteración, **los únicos
errores que quedan en 🟢 en la semilla principal son del tipo «¿error de la verdad?»**.

## 2. Dónde falla el prototipo

1. **Clientes con varios expedientes.** Es la confusión más frecuente: Conservas Rías Altas tiene un
   expediente de reclamación (0142) y otro de contratos (0157), con el mismo interlocutor. Si el correo
   no lleva referencia ni palabras clave, el sistema no puede distinguirlos.
2. **Trabajo sin rastro digital.** Llamadas al móvil, reuniones presenciales y estudio en papel. Pone un
   techo de cobertura de en torno al 91 % en el sintético, y en la realidad probablemente será más bajo.
3. **Interrupciones en el borde de un bloque.** Un correo de 3 minutos de otro asunto *entre* dos
   tramos del mismo expediente se absorbe bien. Al *principio o al final* de un bloque queda como bloque
   propio. Si eso es un error o lo correcto depende de la política del despacho: ¿se imputa un correo de
   3 minutos? (Pregunta para Vento).
4. **Vocabulario jurídico genérico.** Términos como «cláusula», «recurso» o «plazo» aparecen en muchos
   asuntos y generan falsos positivos en la capa semántica, sobre todo en búsquedas de jurisprudencia.
5. **Sesgo del historial.** Si un contacto aparece más en un expediente, el historial empuja hacia ese
   expediente aunque el bloque sea del otro. Además cuenta dos veces la misma pista que ya usan las reglas.
   En parte se compensa con el contexto (iteración 1), pero falta una combinación que tenga en cuenta
   que las evidencias no son independientes.
6. **Descripciones pobres.** Las descripciones facturables salen de plantillas. Son correctas pero
   genéricas, y aquí es donde más puede aportar un LLM.
7. **Capa LLM sin evaluar.** Está implementada (Claude, OpenAI/Azure u Ollama local) y probada con un
   LLM simulado, pero aún no se ha medido con un modelo real.
8. **Cambios de asunto con señal débil.** El contexto puede arrastrar el primer tramo de un asunto nuevo
   al anterior. Se detecta por la confianza baja, pero no se corrige.

### Por qué estas cifras son optimistas

- El dataset sale de **plantillas**: el vocabulario es cerrado y se repite entre semanas.
- El 85 % de los documentos con nombre informativo están en la carpeta del expediente. En un despacho
  real habrá más desorden.
- La verdad de referencia la definimos nosotros. En la realidad, dos abogados imputarían el mismo día
  de forma distinta.
- No hay ruido real: notificaciones, múltiples monitores, ventanas abiertas sin usar…

Por eso la validación con datos reales es imprescindible (siguiente sección).

## 3. Cómo validarlo con datos reales (propuesta para Vento)

1. **Modo sombra (2–4 semanas, 2–3 abogados voluntarios).** El sistema propone en segundo plano y el
   abogado imputa como siempre. Su hoja de horas enviada es la verdad de referencia, y se calculan las
   mismas métricas que en el sintético.
2. **Modo asistido.** El abogado valida en la interfaz. Se mide:
   - tasa de aceptación sin cambios;
   - correcciones por día;
   - **tiempo dedicado a imputar**;
   - **horas facturables capturadas por día** frente al periodo anterior;
   - usabilidad (cuestionario SUS).
3. **Objetivos orientativos** (a acordar con el tutor): precisión ≥ 90 % en bloques auto-aceptados,
   ≤ 20 % de bloques a revisar y menos de 3 minutos diarios de revisión.

## 4. Riesgos

| Riesgo | Impacto | Mitigación |
|---|---|---|
| Privacidad y control laboral (RGPD, LOPDGDD) | Alto | Datos solo visibles para el propio abogado; minimización (metadatos, no contenidos); evaluación de impacto (EIPD) con Vento; transparencia y consentimiento |
| Secreto profesional / confidencialidad | Alto | Procesamiento en la infraestructura de Vento; LLM local o en su tenant; seudonimización antes del LLM |
| Permisos de Microsoft 365 (Graph) | Alto | Dependemos del departamento de IT de Vento: pedirlo pronto y con permisos de solo lectura |
| Integración con su software de facturación | Medio | Si no hay API, exportación CSV |
| Adopción | Alto | Si validar cuesta más que imputar a mano, no se usará: UX de un clic y medir el tiempo de revisión |
| Alucinaciones del LLM | Medio | Solo elige entre expedientes existentes (se descarta cualquier otro) y siempre valida una persona |
| Coste y latencia del LLM | Bajo | Solo para bloques dudosos (pocos al día) |
| Sobreajuste al sintético | Medio | Modo sombra con datos reales antes de dar cifras definitivas |
