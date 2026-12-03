# Evaluation

This page measures the behaviour the project is built around: **declining to answer instead of inventing**. Every number here comes from a script in this repository, and the raw per-question outputs are committed next to the summaries in [`evals/results/`](../evals/results/).

**Read this first: the evaluation is small.** It uses 60 hand-written questions about one short document (`data/Info_cancha.txt`, 76 non-empty lines, about 4 KB), split 35 dev / 25 test. The test split has 10 + 7 answerable questions and 8 out-of-domain ones, so a single question moves a percentage by 6–14 points. The numbers show how this system behaves on this document. They do not show how a RAG system performs in general, and they are not precise.

## 1. What is measured

The pipeline has two places where it can abstain:

1. **The gate.** It runs before the LLM. If the best retrieved chunk's cosine similarity is below the threshold, the system returns the fixed "no tengo esa información" message and never calls the model.
2. **The model and the output guards.** They run after the gate. The model is told to answer only from context, and two filters (language and hedging) can replace its output with a fixed message.

Each place is evaluated separately:

| Stage | Script | Uses the LLM | Question |
|---|---|---|---|
| Gate | [`scripts/eval_gate.py`](../scripts/eval_gate.py) | no | Does the threshold let answerable questions through and stop out-of-domain ones? |
| Answers | [`scripts/eval_answers.py`](../scripts/eval_answers.py) | yes (Cohere) | Of the questions that pass the gate, does the final answer contain the right fact, and does an out-of-domain question still end in an abstention? |

The pure scoring logic lives in [`evals/gate_metrics.py`](../evals/gate_metrics.py) and [`evals/answer_metrics.py`](../evals/answer_metrics.py). It is unit-tested in [`tests/test_eval_harness.py`](../tests/test_eval_harness.py), which runs in CI without Qdrant, models or keys.

## 2. The question set

[`evals/questions.jsonl`](../evals/questions.jsonl) has 60 questions in Rioplatense Spanish, in three groups:

| Group | n | What it is | Labelled with |
|---|---|---|---|
| `answerable` | 24 | Direct questions whose answer is in the document | the key fact, its accepted variants (`key_variants`), and a verbatim quote from the document |
| `answerable_hard` | 17 | Answerable, but phrased away from the source: paraphrase, slang, typos, indirect questions ("Si salgo del laburo a las 20:30…") | same |
| `out_of_domain` | 19 | Not answerable from the document. 7 are obviously off-topic; 12 are near-misses that share vocabulary with it, such as a tournament registration fee or 5-a-side roofed pitches | no key, no quote |

[`scripts/split_questions.py`](../scripts/split_questions.py) checks that every quote appears verbatim in the document and that ids are unique. It then assigns a 60/40 dev/test split, stratified by group, with a fixed seed. The result is 35 dev (14 / 10 / 11) and 25 test (10 / 7 / 8). Labels were written and reviewed before any score was computed. None was changed afterwards.

## 3. Prerequisite: the scores had to be fixed first

The first runtime check ([`docs/evidence/QDRANT_SCORE_CHECK.md`](evidence/QDRANT_SCORE_CHECK.md)) confirmed one thing and found a problem:

- **Confirmed:** the score `langchain-qdrant` returns for a cosine collection is the cosine similarity. It was recomputed by hand from the stored vectors, with a maximum difference of 1e-7. The gate's `score >= threshold` comparison is therefore correct, which closes [ARCHITECTURE.md §5.1](ARCHITECTURE.md#51-inverted-similarity-ranking--fixed-verified-at-runtime).
- **Found:** `src/rag_system.py` loaded `jina-embeddings-v2-base-es` without `trust_remote_code`. Transformers then built a generic `BertModel` and initialised the layers it did not recognise at random. The embeddings were noise: absurd questions ("¿Cuál es la capital de Mongolia?") scored 0.59–0.66, above obvious ones at 0.55–0.59. A threshold cannot separate those. With the model loaded properly, obvious questions score 0.33–0.53 and absurd ones 0.04–0.16.

Every result below uses the corrected load: `trust_remote_code=True` with the model and code revisions pinned. That is now how `src/rag_system.py` loads the model. Results produced before and after moving the fix into `src/` are identical: dev scores were re-run and differed by 0.0.

## 4. Choosing the threshold (dev only)

`eval_gate.py dev` embeds each dev question once, stores its best score (k=5), and sweeps the threshold from 0.30 to 0.90 in steps of 0.05. For each threshold it counts:

- **correct abstentions:** out-of-domain questions refused;
- **incorrect abstentions:** answerable questions refused;
- **incorrect answers:** out-of-domain questions let through to the LLM.

**Selection criterion**, fixed before looking at the results (`SELECTION_CRITERION` in `evals/gate_metrics.py`):

1. Keep the thresholds that let the fewest out-of-domain dev questions through (ideally zero).
2. Among those, take the one with the highest recall over answerable + answerable_hard.
3. If still tied, take the highest threshold: when in doubt, the system should abstain.

Four chunking strategies were compared with the same criterion. They were listed in this order before any result was seen, and an exact tie goes to the earlier one:

| Chunking | Chunks | Best threshold | answerable pass | hard pass | Recall | Out-of-domain pass |
|---|---|---|---|---|---|---|
| `semantic` (the original system) | 5 | 0.50 | 3/14 | 2/10 | 21% | 0/11 |
| `recursive_400` | 13 | 0.90 | 0/14 | 0/10 | 0% | 0/11 |
| `recursive_200` | 28 | 0.60 | 6/14 | 1/10 | 29% | 0/11 |
| **`line` (selected)** | 76 | **0.55** | 12/14 | 4/10 | **67%** | 0/11 |

Source: [`evals/results/selection.md`](../evals/results/selection.md). The full sweep for `line` is in [`evals/results/line/gate_sweep_dev.md`](../evals/results/line/gate_sweep_dev.md):

![Gate sweep on dev, line chunking](../evals/results/line/gate_sweep_dev.png)

With semantic chunking the whole document becomes 5 large chunks. A short question compared against a 1,800-character chunk scores low whether the fact is there or not, so the gate can only reach zero leaks by refusing almost everything. One chunk per line keeps each fact in its own vector.

The thresholds that were in the code before this evaluation, 0.65 in the CLI and manager and 0.7 as the class default, give **0% recall on dev with semantic chunking**: every answerable question was refused. The code now has a single default, `DEFAULT_SIMILARITY_THRESHOLD = 0.55` with `DEFAULT_CHUNKING = "line"`, defined in `src/rag_system.py` and used by `main.py` and `MultiCanchaManager`.

## 5. Results on test

### 5.1 Gate

The test split was run once with the configuration chosen on dev (`eval_gate.py test` refuses to overwrite a test result without `--force`):

| Chunking | Threshold | answerable pass | hard pass | Recall | Incorrect abstentions | Out-of-domain refused | Out-of-domain pass |
|---|---|---|---|---|---|---|---|
| **`line`** | **0.55** | **8/10** | **0/7** | **47%** | **9** | **7/8** | **1/8** |

Source: [`evals/results/line/gate_test.md`](../evals/results/line/gate_test.md).

Test came out worse than dev: recall fell from 67% to 47%, and one out-of-domain question leaked against zero on dev. The threshold and the chunking were both chosen on 35 dev questions, so some of the dev result is fitted to those questions. **The test numbers are the honest ones.**

**Disclosure: the test split was looked at twice.** Semantic chunking was evaluated first as the only candidate. Its dev-selected threshold (0.50) was run on test: 3/10 answerable, 0/7 hard, 18% recall, 8/8 out-of-domain refused ([`evals/results/semantic/gate_test.md`](../evals/results/semantic/gate_test.md)). The decision to try other chunking strategies came after seeing that result. The choice between strategies was made on dev only, by the criterion above, but the test split is no longer untouched. Both test runs are published.

### 5.2 Answers

`eval_answers.py` runs the unmodified `CanchaRAGSystem.answer_question` with `line` / 0.55 and `command-r-plus-08-2024`. A proxy around the model records the raw output before the guards act, so the raw output and the final answer are stored separately (`answers_raw_<split>.jsonl`). The scored verdicts are stored in `answers_scored_<split>.jsonl`. An answer counts as correct when the final answer contains one of the labelled `key_variants`, after lower-casing and removing accents.

Only questions that pass the gate reach the model, so these rates are conditional on passing the gate.

| Split | Reach the model | Contains the key fact | Model abstained wrongly | Answered without the key | Out-of-domain reaching the model | Language / hedging guard fired | Latency median / max | Cost (list price) |
|---|---|---|---|---|---|---|---|---|
| **test** | 9 | **7/8 (88%)** | 1 | 0 | 1, model abstained | 0 / 0 | 3.97 s / 5.74 s | USD 0.012 total, 0.0013 per call |
| dev | 16 | 13/16 (81%) | 2 | 1 | 0 | 0 / 0 | 2.31 s / 21.5 s | USD 0.022 total, 0.0014 per call |

Sources: [`evals/results/answers/answers_test.md`](../evals/results/answers/answers_test.md), [`answers_dev.md`](../evals/results/answers/answers_dev.md).

- The cost is an estimate from Cohere's list price (USD 2.50 / 10.00 per million input / output tokens) and token counts the API reported for every call. It is not taken from an invoice; the run used a free trial key.
- Latency was measured on one machine with a trial key. The three slow dev calls (12–21 s) are probably trial-key queueing; that has not been verified.

**End to end**, counting gate, model and guards over every question in the split (the `end_to_end` block of `answers_<split>.json`):

| Split | Answerable with the correct fact | direct · indirect | Out-of-domain ending without an answer | gate · model · guard |
|---|---|---|---|---|
| **test** | **7/17** | 7/10 · 0/7 | **8/8** | 7 · 1 · 0 |
| dev | 13/24 | 9/14 · 4/10 | 11/11 | 11 · 0 · 0 |

**No invented fact reached the user** on test. All 9 test answers that reached the model were read by hand. Each fact they state is in the document. a21 adds promotional filler ("vivir una experiencia única"), but no new fact.

## 6. Where it fails

These are the failures the evaluation found, read by hand from the raw outputs.

**The gate refuses most indirect questions.** On test, 0 of 7 `answerable_hard` questions passed. Examples: "¿Hay dónde dejar el auto?" (0.38, the document says *estacionamiento*), "dnd keda el complejo" (0.32), "¿Se puede tomar una birra después del partido?" (0.31). The user gets a polite refusal for a question the document answers. This is the cost of a gate that prefers to abstain, and it is the largest weakness measured here.

**Line chunking separates headings from their content.** The document has lines like `Formas de pago:` followed by the items on the next lines. A question about payment matches the heading line strongly (a24, 0.77), the gate passes, and the model receives only `Formas de pago:` with no items. The same happened to a13 (`Podés reservar turnos:`) and a16 (`Contacto`). In a16 and a24 the model correctly said it did not have the information. **In a13 the model invented an answer:** asked how to book, it replied with three generic steps ("Elegí la fecha y hora… Completá tus datos personales… Confirmá la reserva") that are not in the document. The document says to book via the website, WhatsApp or social media. This is the one invented answer the evaluation found. It was on dev, and neither output guard caught it, because the answer was fluent Spanish with no hedging words.

**A near-miss out-of-domain question passed the gate.** o12, "¿Cuánto cuesta inscribir un equipo en el torneo?", scored 0.606 against the price lines. The gate let it through, and the model, given only the three pitch prices, declined ("Mi función es brindarte información sobre la cancha…"). The second layer worked, but the first layer leaked.

**The hedging guard missed a hedge.** h03 was answered correctly ($12.000) but added "Disculpá, no tengo información sobre tarifas para grupos grandes". The guard's phrase list does not include that pattern, so the sentence reached the user. The answer is still correct.

**One label is fragile.** a18 ("¿Cuántas canchas de fútbol 5 tienen?") counts a hit if the answer contains `"4 "` or `"cuatro"`. Here the retrieved lines did not contain the count and the model abstained, so the fragile variant played no role. It could give a false hit on another run.

## 7. How to reproduce

Requirements: Docker with Qdrant on `localhost:6333` (tested with server 1.20.3), the dependencies in `requirements.txt`, and a Cohere key in `.env` for step 4 only.

```bash
python scripts/split_questions.py --check                  # validate labels and split
python scripts/eval_gate.py dev --chunking semantic        # repeat for recursive_400, recursive_200, line
python scripts/eval_gate.py select                         # apply the criterion → evals/results/selection.json
python scripts/eval_gate.py test                           # once; refuses to overwrite without --force
python scripts/eval_answers.py --split test                # calls Cohere (about 9 calls)
python scripts/eval_answers.py --split dev                 # calls Cohere (about 16 calls)
python scripts/eval_answers.py --split test --from-saved   # rebuild a summary from saved rows; no Qdrant or Cohere
pytest tests/test_eval_harness.py                          # harness logic; no Qdrant, models or keys
```

## 8. What this does not show

- **One document, one domain, 60 questions.** A different document, with longer prose or a different structure, could favour a different chunking and threshold. The threshold is fitted to this document, not universal.
- **Small test split.** The 95% intervals on these rates are wide. For example, 8/8 out-of-domain refused is compatible with a true rate well below 100%.
- **String matching for correctness.** "Contains the key fact" does not check that the rest of the answer is true. The a13 failure was caught by reading, not by the metric. Every answer that reached the model is in the raw files for that reason.
- **One model, one run.** The model runs at temperature 0.3, so answers can vary between runs. Each split was run once.
