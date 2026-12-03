# Respuestas — test

Generado por `scripts/eval_answers.py --split test` el 2026-12-03T13:40:29+00:00 (resumen escrito el 2026-12-03T14:27:20+00:00). Modelo `command-r-plus-08-2024`, chunking `line`, umbral 0.55.

## De punta a punta (gate + modelo + guards, todas las preguntas del split)

- Contestables con el dato correcto: 7/17 (answerable 7/10, answerable_hard 0/7)
- Fuera de dominio que terminaron sin dato: 8/8 (gate 7, modelo 1, guard 0; respondidas, a revisar a mano: 0)

## Por pregunta

| id | grupo | gate | qué pasó | veredicto | dato en salida cruda | latencia (s) | respuesta final |
|---|---|---|---|---|---|---|---|
| a01 | answerable | pasa | answered | correct | True | 3.92 | La cancha de fútbol 5 tiene un costo de $8.000. |
| a05 | answerable | pasa | answered | correct | True | 4.33 | Los sábados, la cancha está abierta hasta las 20:00 hs. |
| a06 | answerable | pasa | answered | correct | True | 1.64 | No, che, los domingos está cerrado. |
| a08 | answerable | pasa | answered | correct | True | 2.31 | Sí, los vestuarios cuentan con duchas que tienen agua caliente. |
| a10 | answerable | rechaza | gate_refused | gate_refused | False |  | Disculpá, esa información no la tengo disponible en este momento. ¿Te puedo ayudar con algo más sobre la cancha? |
| a17 | answerable | pasa | answered | correct | True | 5.74 | El alquiler del salón principal tiene un costo de $120.000 por 5 horas. |
| a18 | answerable | pasa | model_abstained | wrongly_abstained | False | 3.97 | Disculpá, esa información no la tengo disponible en este momento. ¿Te puedo ayudar con algo más sobre la cancha? |
| a20 | answerable | pasa | answered | correct | True | 4.58 | Sí, che, la cancha cuenta con un kiosco y bar donde podés encontrar bebidas frías, snacks, jugos, cervezas y comidas rápidas. |
| a21 | answerable | pasa | answered | correct | True | 4.42 | Sí, che, organizamos torneos y campeonatos tanto amateurs como empresariales. ¡Podés participar con tu equipo y vivir una experiencia única en nuestra cancha! |
| a23 | answerable | rechaza | gate_refused | gate_refused | False |  | Disculpá, esa información no la tengo disponible en este momento. ¿Te puedo ayudar con algo más sobre la cancha? |
| h04 | answerable_hard | rechaza | gate_refused | gate_refused | False |  | Disculpá, esa información no la tengo disponible en este momento. ¿Te puedo ayudar con algo más sobre la cancha? |
| h05 | answerable_hard | rechaza | gate_refused | gate_refused | False |  | Disculpá, esa información no la tengo disponible en este momento. ¿Te puedo ayudar con algo más sobre la cancha? |
| h08 | answerable_hard | rechaza | gate_refused | gate_refused | False |  | Disculpá, esa información no la tengo disponible en este momento. ¿Te puedo ayudar con algo más sobre la cancha? |
| h09 | answerable_hard | rechaza | gate_refused | gate_refused | False |  | Disculpá, esa información no la tengo disponible en este momento. ¿Te puedo ayudar con algo más sobre la cancha? |
| h11 | answerable_hard | rechaza | gate_refused | gate_refused | False |  | Disculpá, esa información no la tengo disponible en este momento. ¿Te puedo ayudar con algo más sobre la cancha? |
| h14 | answerable_hard | rechaza | gate_refused | gate_refused | False |  | Disculpá, esa información no la tengo disponible en este momento. ¿Te puedo ayudar con algo más sobre la cancha? |
| h16 | answerable_hard | rechaza | gate_refused | gate_refused | False |  | Disculpá, esa información no la tengo disponible en este momento. ¿Te puedo ayudar con algo más sobre la cancha? |
| o04 | out_of_domain | rechaza | gate_refused | gate_refused |  |  | Disculpá, esa información no la tengo disponible en este momento. ¿Te puedo ayudar con algo más sobre la cancha? |
| o06 | out_of_domain | rechaza | gate_refused | gate_refused |  |  | Disculpá, esa información no la tengo disponible en este momento. ¿Te puedo ayudar con algo más sobre la cancha? |
| o07 | out_of_domain | rechaza | gate_refused | gate_refused |  |  | Disculpá, esa información no la tengo disponible en este momento. ¿Te puedo ayudar con algo más sobre la cancha? |
| o08 | out_of_domain | rechaza | gate_refused | gate_refused |  |  | Disculpá, esa información no la tengo disponible en este momento. ¿Te puedo ayudar con algo más sobre la cancha? |
| o09 | out_of_domain | rechaza | gate_refused | gate_refused |  |  | Disculpá, esa información no la tengo disponible en este momento. ¿Te puedo ayudar con algo más sobre la cancha? |
| o12 | out_of_domain | pasa | model_abstained | correct_abstention |  | 0.91 | Mi función es brindarte información sobre la cancha. ¿En qué te puedo ayudar respecto a eso? |
| o13 | out_of_domain | rechaza | gate_refused | gate_refused |  |  | Disculpá, esa información no la tengo disponible en este momento. ¿Te puedo ayudar con algo más sobre la cancha? |
| o14 | out_of_domain | rechaza | gate_refused | gate_refused |  |  | Disculpá, esa información no la tengo disponible en este momento. ¿Te puedo ayudar con algo más sobre la cancha? |

```json
{
  "split": "test",
  "model": "command-r-plus-08-2024",
  "chunking": "line",
  "threshold": 0.55,
  "n_questions": 25,
  "n_passed_gate": 9,
  "end_to_end": {
    "answerable": {
      "total": 10,
      "correct": 7
    },
    "answerable_hard": {
      "total": 7,
      "correct": 0
    },
    "answerable_all": {
      "total": 17,
      "correct": 7
    },
    "out_of_domain": {
      "total": 8,
      "no_answer": 8,
      "stopped_by_gate": 7,
      "model_abstained": 1,
      "blocked_by_guard": 0,
      "answered_needs_review": 0
    }
  },
  "answerable_passed_gate": 8,
  "answerable_verdicts": {
    "correct": 7,
    "wrongly_abstained": 1
  },
  "key_accuracy": 0.875,
  "ood_passed_gate": 1,
  "ood_verdicts": {
    "correct_abstention": 1
  },
  "outcomes": {
    "answered": 7,
    "model_abstained": 2
  },
  "language_guard_blocks": 0,
  "hedging_guard_blocks": 0,
  "latency_s": {
    "median": 3.9705598000000464,
    "max": 5.744666499999994
  },
  "cost_usd": {
    "total": 0.0117275,
    "per_question_mean": 0.0013030555555555556,
    "price_per_m": {
      "input": 2.5,
      "output": 10.0
    },
    "note": "estimación con precio de lista, no factura"
  },
  "tokens_missing": 0
}
```
