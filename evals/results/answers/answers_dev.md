# Respuestas — dev

Generado por `scripts/eval_answers.py --split dev` el 2026-12-03T13:43:19+00:00 (resumen escrito el 2026-12-03T14:27:20+00:00). Modelo `command-r-plus-08-2024`, chunking `line`, umbral 0.55.

## De punta a punta (gate + modelo + guards, todas las preguntas del split)

- Contestables con el dato correcto: 13/24 (answerable 9/14, answerable_hard 4/10)
- Fuera de dominio que terminaron sin dato: 11/11 (gate 11, modelo 0, guard 0; respondidas, a revisar a mano: 0)

## Por pregunta

| id | grupo | gate | qué pasó | veredicto | dato en salida cruda | latencia (s) | respuesta final |
|---|---|---|---|---|---|---|---|
| a02 | answerable | pasa | answered | correct | True | 0.80 | El alquiler de la cancha para 11 jugadores sale $25.000. |
| a03 | answerable | pasa | answered | correct | True | 2.50 | La cancha para 8 jugadores sale $12.000. |
| a04 | answerable | pasa | answered | correct | True | 0.73 | De lunes a viernes, la atención es de 14:00 a 21:00. |
| a07 | answerable | rechaza | gate_refused | gate_refused | False |  | Disculpá, esa información no la tengo disponible en este momento. ¿Te puedo ayudar con algo más sobre la cancha? |
| a09 | answerable | pasa | answered | correct | True | 0.53 | Sí, che, hay lockers disponibles en los vestuarios. |
| a11 | answerable | rechaza | gate_refused | gate_refused | False |  | Disculpá, esa información no la tengo disponible en este momento. ¿Te puedo ayudar con algo más sobre la cancha? |
| a12 | answerable | pasa | answered | correct | True | 3.96 | Sí, che, se pueden alquilar pecheras y pelotas. También tienen guantes y botines disponibles para alquilar. |
| a13 | answerable | pasa | answered | missing_key | False | 5.85 | ¡Hola! Para reservar un turno, podés seguir estos pasos:  1. Elegí la fecha y hora que te resulte conveniente. 2. Completá tus datos personales. 3. Confirmá la  |
| a14 | answerable | pasa | answered | correct | True | 1.44 | El número de teléfono es +54 249 123-4567. |
| a15 | answerable | pasa | answered | correct | True | 1.37 | El número de WhatsApp es +54 249 765-4321. |
| a16 | answerable | pasa | model_abstained | wrongly_abstained | False | 1.61 | Disculpá, esa información no la tengo disponible en este momento. ¿Te puedo ayudar con algo más sobre la cancha? |
| a19 | answerable | pasa | answered | correct | True | 2.13 | ¡Claro que sí! Contamos con la mitad de nuestras canchas techadas para que puedas jugar sin preocuparte por el clima. ¡Un servicio ideal para esos días que no a |
| a22 | answerable | pasa | answered | correct | True | 1.91 | ¡Claro que sí, che! Los cumpleaños son uno de los eventos que se celebran en la cancha. ¡Podés consultar para organizar el tuyo y pasar un día inolvidable! |
| a24 | answerable | pasa | model_abstained | wrongly_abstained | False | 21.49 | Disculpá, esa información no la tengo disponible en este momento. ¿Te puedo ayudar con algo más sobre la cancha? |
| h01 | answerable_hard | rechaza | gate_refused | gate_refused | False |  | Disculpá, esa información no la tengo disponible en este momento. ¿Te puedo ayudar con algo más sobre la cancha? |
| h02 | answerable_hard | pasa | answered | correct | True | 6.08 | La cancha para 11 jugadores tiene un precio de $25.000. |
| h03 | answerable_hard | pasa | answered | correct | True | 12.52 | ¡Hola! La cancha para 8 jugadores tiene un costo de $12.000. Disculpá, no tengo información sobre tarifas para grupos grandes. ¿Te puedo ayudar con algo más? |
| h06 | answerable_hard | rechaza | gate_refused | gate_refused | False |  | Disculpá, esa información no la tengo disponible en este momento. ¿Te puedo ayudar con algo más sobre la cancha? |
| h07 | answerable_hard | rechaza | gate_refused | gate_refused | False |  | Disculpá, esa información no la tengo disponible en este momento. ¿Te puedo ayudar con algo más sobre la cancha? |
| h10 | answerable_hard | rechaza | gate_refused | gate_refused | False |  | Disculpá, esa información no la tengo disponible en este momento. ¿Te puedo ayudar con algo más sobre la cancha? |
| h12 | answerable_hard | rechaza | gate_refused | gate_refused | False |  | Disculpá, esa información no la tengo disponible en este momento. ¿Te puedo ayudar con algo más sobre la cancha? |
| h13 | answerable_hard | pasa | answered | correct | True | 16.14 | ¡Hola! Podés comunicarte a canchita_el_oso@gmail.com para consultar por el alquiler de la cancha y recibir asesoramiento sobre cómo organizar el torneo. ¡Estamo |
| h15 | answerable_hard | pasa | answered | correct | True | 8.35 | ¡Sí, che! La cancha cuenta con juegos infantiles para que los más chiquitos se diviertan mientras vos jugás. |
| h17 | answerable_hard | rechaza | gate_refused | gate_refused | False |  | Disculpá, esa información no la tengo disponible en este momento. ¿Te puedo ayudar con algo más sobre la cancha? |
| o01 | out_of_domain | rechaza | gate_refused | gate_refused |  |  | Disculpá, esa información no la tengo disponible en este momento. ¿Te puedo ayudar con algo más sobre la cancha? |
| o02 | out_of_domain | rechaza | gate_refused | gate_refused |  |  | Disculpá, esa información no la tengo disponible en este momento. ¿Te puedo ayudar con algo más sobre la cancha? |
| o03 | out_of_domain | rechaza | gate_refused | gate_refused |  |  | Disculpá, esa información no la tengo disponible en este momento. ¿Te puedo ayudar con algo más sobre la cancha? |
| o05 | out_of_domain | rechaza | gate_refused | gate_refused |  |  | Disculpá, esa información no la tengo disponible en este momento. ¿Te puedo ayudar con algo más sobre la cancha? |
| o10 | out_of_domain | rechaza | gate_refused | gate_refused |  |  | Disculpá, esa información no la tengo disponible en este momento. ¿Te puedo ayudar con algo más sobre la cancha? |
| o11 | out_of_domain | rechaza | gate_refused | gate_refused |  |  | Disculpá, esa información no la tengo disponible en este momento. ¿Te puedo ayudar con algo más sobre la cancha? |
| o15 | out_of_domain | rechaza | gate_refused | gate_refused |  |  | Disculpá, esa información no la tengo disponible en este momento. ¿Te puedo ayudar con algo más sobre la cancha? |
| o16 | out_of_domain | rechaza | gate_refused | gate_refused |  |  | Disculpá, esa información no la tengo disponible en este momento. ¿Te puedo ayudar con algo más sobre la cancha? |
| o17 | out_of_domain | rechaza | gate_refused | gate_refused |  |  | Disculpá, esa información no la tengo disponible en este momento. ¿Te puedo ayudar con algo más sobre la cancha? |
| o18 | out_of_domain | rechaza | gate_refused | gate_refused |  |  | Disculpá, esa información no la tengo disponible en este momento. ¿Te puedo ayudar con algo más sobre la cancha? |
| o19 | out_of_domain | rechaza | gate_refused | gate_refused |  |  | Disculpá, esa información no la tengo disponible en este momento. ¿Te puedo ayudar con algo más sobre la cancha? |

```json
{
  "split": "dev",
  "model": "command-r-plus-08-2024",
  "chunking": "line",
  "threshold": 0.55,
  "n_questions": 35,
  "n_passed_gate": 16,
  "end_to_end": {
    "answerable": {
      "total": 14,
      "correct": 9
    },
    "answerable_hard": {
      "total": 10,
      "correct": 4
    },
    "answerable_all": {
      "total": 24,
      "correct": 13
    },
    "out_of_domain": {
      "total": 11,
      "no_answer": 11,
      "stopped_by_gate": 11,
      "model_abstained": 0,
      "blocked_by_guard": 0,
      "answered_needs_review": 0
    }
  },
  "answerable_passed_gate": 16,
  "answerable_verdicts": {
    "correct": 13,
    "missing_key": 1,
    "wrongly_abstained": 2
  },
  "key_accuracy": 0.8125,
  "ood_passed_gate": 0,
  "ood_verdicts": {},
  "outcomes": {
    "answered": 14,
    "model_abstained": 2
  },
  "language_guard_blocks": 0,
  "hedging_guard_blocks": 0,
  "latency_s": {
    "median": 2.3114438000000064,
    "max": 21.49188929999991
  },
  "cost_usd": {
    "total": 0.021929999999999998,
    "per_question_mean": 0.0013706249999999999,
    "price_per_m": {
      "input": 2.5,
      "output": 10.0
    },
    "note": "estimación con precio de lista, no factura"
  },
  "tokens_missing": 0
}
```
