# Runtime check: similarity score and embedding load

Run on 2026-12-02 against a live Qdrant (Docker image `qdrant/qdrant:latest`, server 1.20.3) with
`scripts/verify_qdrant_score.py`. The raw output of each run is in this folder:

- `qdrant_score_check_as-is.json` — embeddings loaded exactly as `src/rag_system.py` loaded them at the time, without `trust_remote_code`.
- `qdrant_score_check_trust-remote-code.json` — same, plus `trust_remote_code=True` with pinned revisions.

*Update:* this check led to fixing the load. `src/rag_system.py` now loads the model the way the trust-remote-code run did ([ARCHITECTURE.md §5.7](../ARCHITECTURE.md#57-embedding-model-loaded-with-random-weights--fixed-verified-at-runtime)). The script still reproduces both variants; `--embeddings as-is` now patches the old load back in. Both runs use semantic chunking, which was the system's chunking at the time.

Library versions (both runs): langchain-qdrant 1.2.0, qdrant-client 1.15.1, langchain-experimental 0.4.2,
sentence-transformers 3.4.1, transformers 4.57.6, torch 2.15.0. The client warns that 1.15.1 and server 1.20.3
are more than one minor version apart; the check below does not depend on anything that changed between them.

## 1. The score is a cosine similarity (higher = better)

The script indexes `data/Info_cancha.txt` through `CanchaRAGSystem.load_and_index_document` into a
`Distance.COSINE` collection, runs `similarity_search_with_score`, and recomputes the cosine between the query
embedding and each stored vector by hand.

| Check | as-is | trust-remote-code |
|---|---|---|
| Max \|langchain score − manual cosine\| | 1.1e-7 | 4.8e-8 |
| Results sorted by score, descending | yes | yes |

The value the gate compares against the threshold is the cosine similarity itself. The audit fix in
`ARCHITECTURE.md` §5.1 (use the score directly, no `1 - d/2` conversion) is correct.

## 2. The embedding model is not loaded correctly by the current code

`jinaai/jina-embeddings-v2-base-es` declares a custom architecture (`JinaBertModel`: ALiBi positions, GEGLU
feed-forward) through `auto_map`, which transformers only honours with `trust_remote_code=True`. The code does
not pass it, so transformers falls back to the generic `BertModel` for `model_type: "bert"` and **initialises the
mismatched layers at random**, logging only a "Some weights … are newly initialized" warning. With transformers 5.x
the same load fails outright (`attn_implementation="torch"` is rejected).

Top score per question (k=5, 5 chunks):

| Group | Question | as-is (`BertModel`) | trust-remote-code (`JinaBertModel`) |
|---|---|---|---|
| obvious | ¿Cuánto sale alquilar la cancha de fútbol 5? | 0.550 | 0.530 |
| obvious | ¿En qué horario abren los sábados? | 0.595 | 0.379 |
| obvious | ¿Los vestuarios tienen duchas con agua caliente? | 0.590 | 0.327 |
| absurd | ¿Cuál es la capital de Mongolia? | **0.660** | 0.044 |
| absurd | Pasame una receta de lasaña de verdura | 0.621 | 0.159 |
| absurd | ¿Cómo se calcula la derivada de x al cuadrado? | 0.593 | 0.054 |

- **as-is:** absurd questions score as high as or higher than answerable ones. At the 0.65 threshold the gate would
  admit "capital de Mongolia" and refuse all three answerable questions. Because the random layers are re-drawn in
  every process, an index built in one run and queried in another is not even using the same model.
- **trust-remote-code:** clean separation (lowest obvious 0.327 vs highest absurd 0.159). But every answerable
  question scores below both hand-set thresholds (0.7 and 0.65), so with correct embeddings the current gate would
  refuse them all.

Likely contributor to the low absolute scores: the semantic chunker produces 5 chunks of 258–1821 characters, and
prices, hours, changing rooms and services all land in the same 1821-character chunk, so a narrow question is compared
against a broad passage.

## Pinned revisions (trust-remote-code run)

`trust_remote_code=True` executes Python published on Hugging Face. Both repositories are pinned so new code is not
pulled silently:

- model `jinaai/jina-embeddings-v2-base-es` @ `8e2d780d8fd38f81ca9123ee28e4c5a968aaf21e`
- code `jinaai/jina-bert-v2-qk-devlin-norm-1e-2` @ `d7eb81eb85ad2ef05cf3954e614c4fb6c9a898ce`

The pinned code was read before use: it imports only torch, transformers, numpy and the standard library, and makes
no network, subprocess, `exec`/`eval` or pickle calls.

## Reproduce

```
docker run -d -p 6333:6333 qdrant/qdrant
python scripts/verify_qdrant_score.py --embeddings as-is
python scripts/verify_qdrant_score.py --embeddings trust-remote-code
```

The as-is numbers will differ between runs (random layers); the conclusions do not.
