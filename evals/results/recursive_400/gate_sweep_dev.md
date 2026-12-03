# Gate sweep — dev — chunking `recursive_400`

Generado por `scripts/eval_gate.py dev --chunking recursive_400` el 2026-12-02T21:37:14+00:00. 35 preguntas, 13 chunks, k=5.

## Criterio

1) Entre los umbrales barridos, quedarse con los que dejan pasar el menor número de preguntas fuera de dominio en dev (idealmente cero). 2) Entre esos, el de mayor recall sobre las contestables (answerable + answerable_hard). 3) Si sigue habiendo empate, el umbral más alto: ante la duda, el sistema prefiere abstenerse.

**Mejor umbral para este chunking: 0.90**

## Barrido

| umbral | answerable pasan | hard pasan | recall contestables | abst. incorrecta | OOD rechazadas (abst. correcta) | OOD pasan (resp. incorrecta) |
|---|---|---|---|---|---|---|
| 0.30 | 14/14 | 7/10 | 88% | 3 | 8/11 | 3/11 |
| 0.35 | 13/14 | 5/10 | 75% | 6 | 8/11 | 3/11 |
| 0.40 | 11/14 | 5/10 | 67% | 8 | 9/11 | 2/11 |
| 0.45 | 10/14 | 3/10 | 54% | 11 | 9/11 | 2/11 |
| 0.50 | 7/14 | 2/10 | 38% | 15 | 10/11 | 1/11 |
| 0.55 | 5/14 | 2/10 | 29% | 17 | 10/11 | 1/11 |
| 0.60 | 3/14 | 0/10 | 12% | 21 | 10/11 | 1/11 |
| 0.65 | 0/14 | 0/10 | 0% | 24 | 11/11 | 0/11 |
| 0.70 | 0/14 | 0/10 | 0% | 24 | 11/11 | 0/11 |
| 0.75 | 0/14 | 0/10 | 0% | 24 | 11/11 | 0/11 |
| 0.80 | 0/14 | 0/10 | 0% | 24 | 11/11 | 0/11 |
| 0.85 | 0/14 | 0/10 | 0% | 24 | 11/11 | 0/11 |
| 0.90 | 0/14 | 0/10 | 0% | 24 | 11/11 | 0/11 |

## Errores con umbral 0.90

| id | grupo | score máx | decisión | pregunta |
|---|---|---|---|---|
| a03 | answerable | 0.620 | rechaza | ¿Qué precio tiene la cancha de fútbol 8? |
| a22 | answerable | 0.609 | rechaza | ¿Se pueden hacer cumpleaños? |
| a19 | answerable | 0.602 | rechaza | ¿Tienen canchas techadas? |
| a11 | answerable | 0.593 | rechaza | ¿Qué tipo de césped tienen las canchas? |
| a02 | answerable | 0.577 | rechaza | ¿Cuánto cuesta alquilar la cancha de fútbol 11? |
| a24 | answerable | 0.522 | rechaza | ¿Qué formas de pago aceptan? |
| a13 | answerable | 0.505 | rechaza | ¿Cómo puedo reservar un turno? |
| a04 | answerable | 0.498 | rechaza | ¿En qué horario atienden de lunes a viernes? |
| a14 | answerable | 0.476 | rechaza | ¿Cuál es el número de teléfono? |
| a12 | answerable | 0.455 | rechaza | ¿Alquilan pecheras y pelotas? |
| a07 | answerable | 0.404 | rechaza | ¿Cuál es la dirección de la cancha? |
| a15 | answerable | 0.400 | rechaza | ¿Cuál es el número de WhatsApp? |
| a09 | answerable | 0.396 | rechaza | ¿Hay lockers en los vestuarios? |
| a16 | answerable | 0.305 | rechaza | ¿Cuál es el mail de contacto? |
| h13 | answerable_hard | 0.572 | rechaza | Tengo una empresa y quiero armar un torneo usando su complejo como sede, ¿a quién le escribo? |
| h12 | answerable_hard | 0.559 | rechaza | ¿Hasta qué hora de la noche puedo tener el salón? |
| h02 | answerable_hard | 0.491 | rechaza | q precio tiene la canch de 11 jugadors |
| h17 | answerable_hard | 0.449 | rechaza | ¿Tienen cancha de pádel? |
| h03 | answerable_hard | 0.408 | rechaza | Somos 16 amigos y queremos jugar 8 contra 8, ¿cuánto nos sale? |
| h15 | answerable_hard | 0.350 | rechaza | ¿Hay algo para que se entretengan los nenes mientras juego? |
| h01 | answerable_hard | 0.342 | rechaza | cuanto sale el f5 |
| h06 | answerable_hard | 0.275 | rechaza | tengo q llevar mi propia pelota o me prestan? |
| h07 | answerable_hard | 0.263 | rechaza | ¿Me puedo bañar después del partido? |
| h10 | answerable_hard | 0.256 | rechaza | Si llueve, ¿se suspende el partido? |

![curva](gate_sweep_dev.png)
