# Gate sweep — dev — chunking `line`

Generado por `scripts/eval_gate.py dev --chunking line` el 2026-12-02T21:37:43+00:00. 35 preguntas, 76 chunks, k=5.

## Criterio

1) Entre los umbrales barridos, quedarse con los que dejan pasar el menor número de preguntas fuera de dominio en dev (idealmente cero). 2) Entre esos, el de mayor recall sobre las contestables (answerable + answerable_hard). 3) Si sigue habiendo empate, el umbral más alto: ante la duda, el sistema prefiere abstenerse.

**Mejor umbral para este chunking: 0.55**

## Barrido

| umbral | answerable pasan | hard pasan | recall contestables | abst. incorrecta | OOD rechazadas (abst. correcta) | OOD pasan (resp. incorrecta) |
|---|---|---|---|---|---|---|
| 0.30 | 14/14 | 10/10 | 100% | 0 | 4/11 | 7/11 |
| 0.35 | 14/14 | 9/10 | 96% | 1 | 5/11 | 6/11 |
| 0.40 | 14/14 | 8/10 | 92% | 2 | 6/11 | 5/11 |
| 0.45 | 14/14 | 5/10 | 79% | 5 | 7/11 | 4/11 |
| 0.50 | 14/14 | 4/10 | 75% | 6 | 9/11 | 2/11 |
| 0.55 | 12/14 | 4/10 | 67% | 8 | 11/11 | 0/11 |
| 0.60 | 11/14 | 3/10 | 58% | 10 | 11/11 | 0/11 |
| 0.65 | 9/14 | 1/10 | 42% | 14 | 11/11 | 0/11 |
| 0.70 | 7/14 | 0/10 | 29% | 17 | 11/11 | 0/11 |
| 0.75 | 4/14 | 0/10 | 17% | 20 | 11/11 | 0/11 |
| 0.80 | 1/14 | 0/10 | 4% | 23 | 11/11 | 0/11 |
| 0.85 | 1/14 | 0/10 | 4% | 23 | 11/11 | 0/11 |
| 0.90 | 0/14 | 0/10 | 0% | 24 | 11/11 | 0/11 |

## Errores con umbral 0.55

| id | grupo | score máx | decisión | pregunta |
|---|---|---|---|---|
| a11 | answerable | 0.540 | rechaza | ¿Qué tipo de césped tienen las canchas? |
| a07 | answerable | 0.520 | rechaza | ¿Cuál es la dirección de la cancha? |
| h12 | answerable_hard | 0.483 | rechaza | ¿Hasta qué hora de la noche puedo tener el salón? |
| h07 | answerable_hard | 0.449 | rechaza | ¿Me puedo bañar después del partido? |
| h17 | answerable_hard | 0.444 | rechaza | ¿Tienen cancha de pádel? |
| h01 | answerable_hard | 0.408 | rechaza | cuanto sale el f5 |
| h06 | answerable_hard | 0.379 | rechaza | tengo q llevar mi propia pelota o me prestan? |
| h10 | answerable_hard | 0.309 | rechaza | Si llueve, ¿se suspende el partido? |

![curva](gate_sweep_dev.png)
