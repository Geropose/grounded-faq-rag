# Gate sweep — dev — chunking `recursive_200`

Generado por `scripts/eval_gate.py dev --chunking recursive_200` el 2026-12-02T21:37:28+00:00. 35 preguntas, 28 chunks, k=5.

## Criterio

1) Entre los umbrales barridos, quedarse con los que dejan pasar el menor número de preguntas fuera de dominio en dev (idealmente cero). 2) Entre esos, el de mayor recall sobre las contestables (answerable + answerable_hard). 3) Si sigue habiendo empate, el umbral más alto: ante la duda, el sistema prefiere abstenerse.

**Mejor umbral para este chunking: 0.60**

## Barrido

| umbral | answerable pasan | hard pasan | recall contestables | abst. incorrecta | OOD rechazadas (abst. correcta) | OOD pasan (resp. incorrecta) |
|---|---|---|---|---|---|---|
| 0.30 | 14/14 | 9/10 | 96% | 1 | 5/11 | 6/11 |
| 0.35 | 14/14 | 8/10 | 92% | 2 | 7/11 | 4/11 |
| 0.40 | 13/14 | 6/10 | 79% | 5 | 8/11 | 3/11 |
| 0.45 | 11/14 | 5/10 | 67% | 8 | 9/11 | 2/11 |
| 0.50 | 9/14 | 3/10 | 50% | 12 | 9/11 | 2/11 |
| 0.55 | 8/14 | 1/10 | 38% | 15 | 10/11 | 1/11 |
| 0.60 | 6/14 | 1/10 | 29% | 17 | 11/11 | 0/11 |
| 0.65 | 2/14 | 0/10 | 8% | 22 | 11/11 | 0/11 |
| 0.70 | 0/14 | 0/10 | 0% | 24 | 11/11 | 0/11 |
| 0.75 | 0/14 | 0/10 | 0% | 24 | 11/11 | 0/11 |
| 0.80 | 0/14 | 0/10 | 0% | 24 | 11/11 | 0/11 |
| 0.85 | 0/14 | 0/10 | 0% | 24 | 11/11 | 0/11 |
| 0.90 | 0/14 | 0/10 | 0% | 24 | 11/11 | 0/11 |

## Errores con umbral 0.60

| id | grupo | score máx | decisión | pregunta |
|---|---|---|---|---|
| a02 | answerable | 0.584 | rechaza | ¿Cuánto cuesta alquilar la cancha de fútbol 11? |
| a11 | answerable | 0.553 | rechaza | ¿Qué tipo de césped tienen las canchas? |
| a04 | answerable | 0.543 | rechaza | ¿En qué horario atienden de lunes a viernes? |
| a12 | answerable | 0.471 | rechaza | ¿Alquilan pecheras y pelotas? |
| a15 | answerable | 0.454 | rechaza | ¿Cuál es el número de WhatsApp? |
| a09 | answerable | 0.427 | rechaza | ¿Hay lockers en los vestuarios? |
| a07 | answerable | 0.426 | rechaza | ¿Cuál es la dirección de la cancha? |
| a24 | answerable | 0.396 | rechaza | ¿Qué formas de pago aceptan? |
| h02 | answerable_hard | 0.527 | rechaza | q precio tiene la canch de 11 jugadors |
| h03 | answerable_hard | 0.500 | rechaza | Somos 16 amigos y queremos jugar 8 contra 8, ¿cuánto nos sale? |
| h12 | answerable_hard | 0.483 | rechaza | ¿Hasta qué hora de la noche puedo tener el salón? |
| h17 | answerable_hard | 0.478 | rechaza | ¿Tienen cancha de pádel? |
| h15 | answerable_hard | 0.426 | rechaza | ¿Hay algo para que se entretengan los nenes mientras juego? |
| h01 | answerable_hard | 0.383 | rechaza | cuanto sale el f5 |
| h07 | answerable_hard | 0.382 | rechaza | ¿Me puedo bañar después del partido? |
| h06 | answerable_hard | 0.342 | rechaza | tengo q llevar mi propia pelota o me prestan? |
| h10 | answerable_hard | 0.292 | rechaza | Si llueve, ¿se suspende el partido? |

![curva](gate_sweep_dev.png)
