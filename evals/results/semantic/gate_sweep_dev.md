# Gate sweep — dev — chunking `semantic`

Generado por `scripts/eval_gate.py dev --chunking semantic` el 2026-12-02T21:37:00+00:00. 35 preguntas, 5 chunks, k=5.

## Criterio

1) Entre los umbrales barridos, quedarse con los que dejan pasar el menor número de preguntas fuera de dominio en dev (idealmente cero). 2) Entre esos, el de mayor recall sobre las contestables (answerable + answerable_hard). 3) Si sigue habiendo empate, el umbral más alto: ante la duda, el sistema prefiere abstenerse.

**Mejor umbral para este chunking: 0.50**

## Barrido

| umbral | answerable pasan | hard pasan | recall contestables | abst. incorrecta | OOD rechazadas (abst. correcta) | OOD pasan (resp. incorrecta) |
|---|---|---|---|---|---|---|
| 0.30 | 11/14 | 5/10 | 67% | 8 | 10/11 | 1/11 |
| 0.35 | 8/14 | 4/10 | 50% | 12 | 10/11 | 1/11 |
| 0.40 | 5/14 | 4/10 | 38% | 15 | 10/11 | 1/11 |
| 0.45 | 3/14 | 3/10 | 25% | 18 | 10/11 | 1/11 |
| 0.50 | 3/14 | 2/10 | 21% | 19 | 11/11 | 0/11 |
| 0.55 | 1/14 | 2/10 | 12% | 21 | 11/11 | 0/11 |
| 0.60 | 0/14 | 0/10 | 0% | 24 | 11/11 | 0/11 |
| 0.65 | 0/14 | 0/10 | 0% | 24 | 11/11 | 0/11 |
| 0.70 | 0/14 | 0/10 | 0% | 24 | 11/11 | 0/11 |
| 0.75 | 0/14 | 0/10 | 0% | 24 | 11/11 | 0/11 |
| 0.80 | 0/14 | 0/10 | 0% | 24 | 11/11 | 0/11 |
| 0.85 | 0/14 | 0/10 | 0% | 24 | 11/11 | 0/11 |
| 0.90 | 0/14 | 0/10 | 0% | 24 | 11/11 | 0/11 |

## Errores con umbral 0.50

| id | grupo | score máx | decisión | pregunta |
|---|---|---|---|---|
| a11 | answerable | 0.450 | rechaza | ¿Qué tipo de césped tienen las canchas? |
| a14 | answerable | 0.409 | rechaza | ¿Cuál es el número de teléfono? |
| a07 | answerable | 0.383 | rechaza | ¿Cuál es la dirección de la cancha? |
| a12 | answerable | 0.364 | rechaza | ¿Alquilan pecheras y pelotas? |
| a04 | answerable | 0.357 | rechaza | ¿En qué horario atienden de lunes a viernes? |
| a15 | answerable | 0.314 | rechaza | ¿Cuál es el número de WhatsApp? |
| a09 | answerable | 0.312 | rechaza | ¿Hay lockers en los vestuarios? |
| a16 | answerable | 0.305 | rechaza | ¿Cuál es el mail de contacto? |
| a13 | answerable | 0.300 | rechaza | ¿Cómo puedo reservar un turno? |
| a22 | answerable | 0.198 | rechaza | ¿Se pueden hacer cumpleaños? |
| a24 | answerable | 0.175 | rechaza | ¿Qué formas de pago aceptan? |
| h17 | answerable_hard | 0.476 | rechaza | ¿Tienen cancha de pádel? |
| h02 | answerable_hard | 0.409 | rechaza | q precio tiene la canch de 11 jugadors |
| h03 | answerable_hard | 0.322 | rechaza | Somos 16 amigos y queremos jugar 8 contra 8, ¿cuánto nos sale? |
| h07 | answerable_hard | 0.263 | rechaza | ¿Me puedo bañar después del partido? |
| h06 | answerable_hard | 0.260 | rechaza | tengo q llevar mi propia pelota o me prestan? |
| h10 | answerable_hard | 0.256 | rechaza | Si llueve, ¿se suspende el partido? |
| h01 | answerable_hard | 0.236 | rechaza | cuanto sale el f5 |
| h15 | answerable_hard | 0.223 | rechaza | ¿Hay algo para que se entretengan los nenes mientras juego? |

![curva](gate_sweep_dev.png)
