# Selección de chunking y umbral (solo dev)

Generado por `scripts/eval_gate.py select` el 2026-12-02T21:37:50+00:00.

## Criterio

1) Entre los umbrales barridos, quedarse con los que dejan pasar el menor número de preguntas fuera de dominio en dev (idealmente cero). 2) Entre esos, el de mayor recall sobre las contestables (answerable + answerable_hard). 3) Si sigue habiendo empate, el umbral más alto: ante la duda, el sistema prefiere abstenerse. Entre estrategias de chunking se aplica el mismo criterio sobre todos los pares (chunking, umbral); si dos estrategias empatan, gana la que figura primero en la lista de candidatas, que está ordenada de la más parecida al sistema original a la más distinta.

| chunking | mejor umbral | answerable pasan | hard pasan | recall | OOD pasan |
|---|---|---|---|---|---|
| `semantic` | 0.50 | 3/14 | 2/10 | 21% | 0/11 |
| `recursive_400` | 0.90 | 0/14 | 0/10 | 0% | 0/11 |
| `recursive_200` | 0.60 | 6/14 | 1/10 | 29% | 0/11 |
| `line` **(elegido)** | 0.55 | 12/14 | 4/10 | 67% | 0/11 |

**Elegido: `line` con umbral 0.55.**
