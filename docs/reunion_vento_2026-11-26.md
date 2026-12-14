# Reunión con Vento — 26/11/2026

Notas tomadas durante la reunión con una abogada de Vento. Muchas cosas que se dijeron eran ideas
sueltas y no compromisos, así que se separan los **hechos sobre cómo trabajan hoy** de las **ideas**.

## Cómo imputan hoy (hechos)

- **Imputan a diario.** Se espera un mínimo de **6 horas imputadas al día**.
- Lo hacen en **su propia plataforma de gestión**. Cada entrada lleva **fecha, horas y motivo**
  (la descripción), y el expediente se elige en un **desplegable con los expedientes de cada cliente**.
- La actividad que no es de un cliente (reuniones internas, llamadas, etc.) va a **expedientes
  internos aparte**.
- Las imputaciones se pueden **modificar durante 15 días**.
- En cada expediente se ve el **total imputado por cada abogado**.
- **Cambian de tarea con mucha frecuencia.**
- **Todos usan Copilot** (Microsoft 365).
- Los equipos tienen **limitaciones de hardware**.

### Campos de un expediente

Al crear un expediente se rellenan: cliente; asunto (con categorías fijas); notas; oficina de
referencia; **área** (administrativo, jurídico, laboral…); materia; captador o venta cruzada;
prescriptor; **responsable**; **contrario** (la contraparte). Después hay una comprobación de
**conflicto de intereses por NIF** y una página de presupuesto, que es opcional y casi siempre se salta.

## Ideas que surgieron (no son compromisos)

- Capturar automáticamente lo que se hace y usarlo como **recordatorio** o propuesta.
- Poder **añadir a mano lo que no deja registro**.
- **Imputar por voz**, diciéndoselo a la IA.
- **Enviar los datos a Copilot.**
- La **monitorización es aceptable con mucho cuidado de seguridad: nada de registrar lo que se teclea.**

## Qué sigue sin saberse

- Cómo nombran carpetas, documentos y asuntos de correo, y si usan el número de expediente en ellos.
- La unidad mínima de imputación (¿0,1 h?) y si los correos cortos se imputan aparte.
- La política formal de uso de IA con datos de clientes.

## Implicaciones para el TFG

| Dato | Implicación |
|---|---|
| Entrada = fecha + horas + motivo, expediente desde un desplegable | Coincide con nuestro bloque propuesto (expediente, horas, descripción). La exportación a su plataforma es sencilla |
| Expedientes internos para lo que no es de cliente | Ya lo modelamos (`INT-*`). Hay que mantenerlo en el nuevo generador |
| Mínimo 6 h al día | Nueva función: avisar si el día propuesto y validado no llega a 6 h. Nueva métrica: horas propuestas frente a horas trabajadas por día |
| Modificables durante 15 días | La validación no tiene por qué ser al momento: ventana de corrección de 15 días, y el aprendizaje usa lo corregido en ese plazo |
| Cambios de tarea frecuentes | El generador independiente debe reflejar bloques cortos y muchos cambios, sin suavizarlo |
| Campos del expediente (área, responsable, contrario…) | Ampliar el modelo `Expediente` y la ficha que usa el motor con área, responsable y oficina |
| Nada de teclas, mucho cuidado con la monitorización | El agente solo registra la aplicación activa, el título de la ventana y la inactividad. Nunca teclas ni contenido. Va en los requisitos no funcionales |
| Limitaciones de hardware | El LLM no puede ejecutarse en los portátiles de los abogados. «Modelos locales» = en un servidor del despacho, no en cada equipo |
| Usan Copilot | Alternativa a valorar: un LLM dentro de su propio tenant. Se menciona en la arquitectura como opción futura |
| Imputación por voz | Fuera del alcance. Se cita como trabajo futuro |
