# grounded-faq-rag

A closed-domain RAG assistant for Spanish-language business FAQs, built so that it declines to answer instead of inventing prices, hours or services.

![Two real terminal runs. First: "¿Cuánto sale la cancha de fútbol 5?" scores 0.672, at or above the 0.55 threshold, so the gate passes, the LLM is called and the answer gives the $8.000 price. Second: "¿Cuánto hay que dejar de seña para reservar?" scores 0.452, below 0.55, so the gate refuses, the LLM is not called and the fixed "no tengo esa información" message is returned.](docs/img/demo_runs.svg)

<sub>Real output of [`scripts/capture_demo_runs.py`](scripts/capture_demo_runs.py) against the sample document. The second question is out of domain: the document says nothing about deposits.</sub>

![Python](https://img.shields.io/badge/Python-3.10%2B-blue)
![License](https://img.shields.io/badge/License-MIT-green)
![Status](https://img.shields.io/badge/Status-Prototype%20(archived)-lightgrey)

## Overview

Small businesses answer the same handful of questions all day — opening hours, prices, whether the venue has parking. A generic LLM chatbot handles the phrasing well but fails the part that actually matters: if it doesn't know the price, it makes one up, and the business ends up honouring a number it never set.

This project is a retrieval-augmented assistant for a football pitch rental business that treats *refusing to answer* as the correct behaviour. A single plain-text or PDF file describes the venue; the system splits it into one chunk per line, embeds it with a Spanish-specific model, and stores it in Qdrant. Every question is first matched against the index, and **if no chunk clears a similarity threshold the system returns a fixed "I don't have that information" message without ever calling the LLM** — which removes the hallucination path entirely and avoids paying for a generation that was going to be wrong. When context does clear the threshold, a restrictive system prompt plus two post-generation filters (language check and hedging check) guard the output. It answers in Argentine Spanish, using *voseo*, because that is how the customers write.

The architecture is multi-tenant underneath: `MultiCanchaManager` gives each venue its own Qdrant collection and its own source document, with a JSON registry, lazy loading and deactivation that leaves the index intact. That layer is implemented and unit-tested; the two query interfaces in this repository each run against a single venue, so exposing it is the remaining work — described under [Architecture](#architecture).

**Status: prototype, no longer developed.** It was built as an attempt at a small business venture that was abandoned before reaching production. The code runs, following the defects documented in [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) §5 — two of which broke the primary query path — which were found by reading the source and fixed. The design has parts that were specified and never built; those are declared in §3.3 and §3.4. It was never load-tested and never deployed. The one thing that is measured is the behaviour the project exists for — abstaining instead of inventing — on a small question set; see [Results](#results). No other performance metric is claimed.

**On this repository's history.** This repository is a curated republication of an earlier prototype. The code predates it; it was revisited, audited against the libraries' documented behaviour, and documented before publication — the six defects found in that pass are catalogued in [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md), together with a seventh that only the later runtime evaluation could reveal. The commit history begins at publication rather than at development.

## Key Features

- **Abstention before generation.** A similarity gate rejects out-of-scope questions *before* the LLM call, so the model is never given the opportunity to hallucinate an answer it has no source for.
  The score comparison behind this gate was corrected during the documentation audit, following `langchain-qdrant`'s documented contract for cosine collections, where the returned value is already a similarity rather than a distance. It has since been verified against a live Qdrant instance by recomputing the cosine from the stored vectors ([evidence](docs/evidence/QDRANT_SCORE_CHECK.md)). The threshold (0.55) was chosen on a dev question set by a written criterion, not by hand ([docs/EVALUATION.md](docs/EVALUATION.md)).
- **Spanish-first retrieval.** Uses `jina-embeddings-v2-base-es` rather than a multilingual default, and runs it on CPU so no GPU is needed.
- **Line chunking, chosen by measurement.** Each non-empty line of the document is one chunk, so a short question is compared against a single fact rather than a paragraph. It beat semantic and fixed-size chunking on the dev set. The original semantic chunker is still available (`chunking="semantic"`). The known cost is that a heading such as "Formas de pago:" is separated from the items below it ([where it fails](docs/EVALUATION.md#6-where-it-fails)).
- **Two output guards.** A word-boundary language check catches answers that drifted into English; a hedging check rejects answers containing uncertainty markers ("creo que", "posiblemente") and falls back to the safe message.

## Results

Measured on 60 hand-written questions about the sample document, split 35 dev / 25 test. The chunking and the threshold were chosen on dev; the table is the test split. **This is a small set on a single document:** one question moves a rate by 6–14 points, and the test split has been looked at twice. The method, the dev results and real failure examples are in [docs/EVALUATION.md](docs/EVALUATION.md).

| Test split (line chunking, threshold 0.55) | Result |
|---|---|
| Answerable questions that pass the gate | 8/10 direct · 0/7 indirect (47% overall) |
| Out-of-domain questions stopped by the gate | 7/8 |
| Answers containing the correct fact, of those that reached the LLM | 7/8 |
| Out-of-domain questions that reached the LLM and were still declined | 1/1 |
| Output guards fired (language / hedging) | 0 / 0 |
| LLM latency, median | 3.97 s |
| Estimated cost per LLM call (list price) | USD 0.0013 |
| **End to end:** answerable questions answered with the correct fact | **7/17** (7/10 direct · 0/7 indirect) |
| **End to end:** out-of-domain questions that ended without an answer | **8/8** (7 gate · 1 model) |

On manual review, no invented fact reached the user on the test split. The main failure is caution: indirect phrasings ("¿Hay dónde dejar el auto?") are refused at the gate. On dev, one invented answer did get through ([details](docs/EVALUATION.md#6-where-it-fails)).

![Threshold sweep on the dev split, line chunking. Left: maximum similarity score per question, by group, with the chosen 0.55 threshold as a dashed line — all out-of-domain questions fall below it, most answerable ones above, and the indirect ones spread on both sides. Right: share of each group that passes the gate as the threshold rises from 0.30 to 0.90; at 0.55 the out-of-domain line reaches 0% while about 86% of direct and 40% of indirect answerable questions still pass.](docs/img/threshold_sweep_dev.png)

<sub>Dev split, from [`scripts/eval_gate.py`](scripts/eval_gate.py); regenerated from the saved scores by [`scripts/make_threshold_chart.py`](scripts/make_threshold_chart.py). Labels are in Spanish, as in the eval outputs.</sub>

Every figure comes from [`scripts/eval_gate.py`](scripts/eval_gate.py) and [`scripts/eval_answers.py`](scripts/eval_answers.py); the outputs, per question, are in [`evals/results/`](evals/results/).

## Architecture

```mermaid
flowchart TD
    subgraph Ingestion
        DOC["Source document<br/>(.txt / .pdf)"]
        LOAD["TextLoader / PDFPlumberLoader"]
        CHUNK["Line chunking<br/>(one chunk per non-empty line)"]
        DOC --> LOAD --> CHUNK
    end

    subgraph Embedding
        EMB["jina-embeddings-v2-base-es<br/>768-dim, CPU, normalized"]
    end

    subgraph Storage
        QDRANT[("Qdrant<br/>one collection per venue<br/>cosine distance")]
    end

    subgraph Query
        Q["User question"]
        SEARCH["similarity_search_with_score<br/>k=5"]
        GATE{"max cosine >=<br/>0.55?"}
        FALLBACK["Fixed message:<br/>information not available"]
        REPHRASE["Fixed message:<br/>please rephrase"]
        PROMPT["ChatPromptTemplate<br/>+ restrictive system prompt"]
        LLM["Cohere<br/>command-r-plus-08-2024<br/>temperature 0.3"]
        LANG{"Language check"}
        HEDGE{"Hedging check"}
        ANSWER["Answer to user"]
    end

    CHUNK --> EMB --> QDRANT
    Q --> EMB
    Q --> SEARCH
    SEARCH --> QDRANT
    QDRANT --> GATE
    GATE -- no --> FALLBACK
    GATE -- yes --> PROMPT --> LLM --> LANG
    LANG -- drifted to English --> REPHRASE
    LANG -- passes --> HEDGE
    HEDGE -- hedging found --> FALLBACK
    HEDGE -- passes --> ANSWER

    subgraph Interfaces
        CLI["Query CLI<br/>--modo cli"]
        API["Query API<br/>--modo api"]
        MULTI["Admin CLI<br/>--modo multi"]
        REGISTRY["Venue registry<br/>canchas_config.json"]
    end

    CLI --> Q
    API --> Q
    MULTI --> REGISTRY
```

**Components**

| Component | Responsibility |
|---|---|
| `main.py` | Single entry point. Argument parsing, three run modes, FastAPI app factory. |
| `src/rag_system.py` — `CanchaRAGSystem` | The RAG pipeline: indexing, retrieval, the similarity gate, prompt assembly, LLM call, output guards. |
| `src/multi_cancha_manager.py` — `MultiCanchaManager` | Multi-tenant layer. Maps venue names to Qdrant collections, persists a JSON registry, lazily instantiates one `CanchaRAGSystem` per venue. |
| `data/Info_cancha.txt` | Sample knowledge base (fictional venue) used as the default document. |
| `install_windows.py`, `fix_dependencies.py` | Windows setup helpers — install dependencies in an order that avoids native build failures. |

**Entry points**

Two query interfaces — the interactive CLI (`--modo cli`) and the FastAPI server (`--modo api`) — plus a multi-venue administration CLI (`--modo multi`). Both query interfaces run against a single venue; the administration CLI registers and lists venues but does not query them.

**Multi-tenant layer**

`MultiCanchaManager` gives each venue its own Qdrant collection and its own source document, persisted in a JSON registry, with lazy loading and activate/deactivate support. The layer is implemented and unit-tested; no query interface reaches it. `MultiCanchaManager.consultar()` answers a question against a named venue, and nothing calls it — `--modo multi` only registers venues, and there is no HTTP route for per-venue queries. A multi-venue FastAPI app existed at one point and was never wired into `main.py`. Exposing this layer is the project's largest open gap; see [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) §3.3.

## Tech Stack

| Technology | Used for | Why it was chosen | Ownership |
|---|---|---|---|
| **Python 3.10+** | Everything | Ecosystem for the LLM/vector tooling below | — |
| **Cohere `command-r-plus-08-2024`** | Answer generation | Had a free tier at the time and produced better Spanish output than the alternatives evaluated | Third-party hosted API |
| **`jinaai/jina-embeddings-v2-base-es`** | Embeddings (768-dim) | Spanish-specific and small enough to run on CPU, which was the hardware constraint | Third-party model (own license) |
| **Qdrant** | Vector store | First vector database the team could get working and reason about; cosine distance, one collection per tenant | Third-party (Apache-2.0), run via Docker |
| **LangChain** (`-cohere`, `-qdrant`, `-community`, `-experimental`) | Loaders, `SemanticChunker` (optional), prompt templating, vector-store adapter | Avoided writing glue for each provider; `SemanticChunker` was the specific draw | Third-party (MIT) |
| **FastAPI + Uvicorn** | HTTP API | Async, automatic OpenAPI docs at `/docs`, Pydantic validation already in the stack | Third-party (MIT) |
| **pytest** | Unit tests of the output guards, the gate's control flow and the venue manager, with Qdrant and Cohere mocked | Exercises that logic without network calls or API spend. The unit tests are not system evaluation — the similarity test asserted the code's own assumption about Qdrant's score rather than Qdrant's contract, which is why §5.1 survived to the audit. System behaviour is measured separately by the eval scripts ([docs/EVALUATION.md](docs/EVALUATION.md)), whose scoring logic has its own tests that run in CI | Third-party (MIT) |
| **`CanchaRAGSystem`, `MultiCanchaManager`, API layer, test suite** | The pipeline itself | — | **Original work in this repository** |

No third-party source code is vendored into this repository; every dependency is installed via pip. See [LICENSE](LICENSE).

## Getting Started

Full instructions, including troubleshooting, are in [docs/SETUP.md](docs/SETUP.md).

```bash
git clone https://github.com/Geropose/grounded-faq-rag.git
cd grounded-faq-rag

python -m venv venv
venv\Scripts\activate          # Windows;  source venv/bin/activate on Linux/macOS
pip install -r requirements.txt
```

Add your Cohere key:

```bash
cp .env.example .env           # then edit .env and set SECRET_KEY_COHERE
```

Start Qdrant (Docker required):

```bash
docker run -d -p 6333:6333 -p 6334:6334 -v "$PWD/qdrant_storage:/qdrant/storage" --name qdrant-local qdrant/qdrant
```

Run it:

```bash
python main.py --modo cli
```

The first run downloads the embedding model from Hugging Face. CLI mode indexes `data/Info_cancha.txt` on every start, recreating the collection rather than appending to it, so each run is a clean rebuild. Other modes:

```bash
python main.py --modo api --puerto 8000
```

`uvicorn main:app` does not work: the app is built by a factory (`crear_servidor_api()`) rather than exposed as a module-level `app`, so the command above is the way to start the server.

API endpoints: `GET /` (status), `POST /consultar` (ask a question), `POST /cargar_archivo` (re-index a document from `data/`), `GET /salud` (health check). Interactive docs at `http://localhost:8000/docs`.

Tests (no API key needed — Cohere is mocked; the one integration test is skipped when Qdrant is not running):

```bash
pytest
```

The evaluation harness's own logic runs with nothing but pytest installed, and is what CI runs:

```bash
pytest tests/test_eval_harness.py
```

Re-running the evaluation itself is described in [docs/EVALUATION.md §7](docs/EVALUATION.md#7-how-to-reproduce).

## Project Structure

```
.
├── main.py                       # Entry point: CLI / API / multi-venue modes
├── src/
│   ├── rag_system.py             # CanchaRAGSystem — indexing, retrieval, gate, generation, guards
│   └── multi_cancha_manager.py   # MultiCanchaManager — one Qdrant collection per venue
├── data/
│   └── Info_cancha.txt           # Sample knowledge base (fictional venue)
├── tests/
│   ├── test_rag_system.py        # Unit tests with mocked Qdrant and Cohere
│   └── test_eval_harness.py      # Tests of the evaluation scoring logic (run in CI)
├── evals/
│   ├── questions.jsonl           # 60 labelled questions, dev/test split
│   ├── gate_metrics.py           # Gate sweep and threshold selection (pure logic)
│   ├── answer_metrics.py         # Answer scoring (pure logic)
│   ├── pinned_embeddings.py      # Builds the system for the eval scripts
│   └── results/                  # Every eval output, per question and summarised
├── scripts/
│   ├── split_questions.py        # Validates labels and assigns the dev/test split
│   ├── eval_gate.py              # Gate evaluation, no LLM
│   ├── eval_answers.py           # Answer evaluation, calls Cohere
│   └── verify_qdrant_score.py    # Runtime check of the similarity score
├── docs/
│   ├── ARCHITECTURE.md           # Deep technical dive, ADRs, known limitations
│   ├── EVALUATION.md             # Method, results and failure examples
│   ├── evidence/                 # Runtime evidence (score check)
│   └── SETUP.md                  # Detailed installation and configuration
├── install_windows.py            # Windows dependency installer (ordered, avoids build errors)
├── fix_dependencies.py           # Repairs a known LangChain/HuggingFace install conflict
├── .github/workflows/tests.yml   # CI: eval-harness tests
├── requirements.txt
├── pytest.ini
└── .env.example
```

## License

[MIT](LICENSE). No third-party code is vendored; runtime dependencies and the Hugging Face embedding model keep their own licenses.
