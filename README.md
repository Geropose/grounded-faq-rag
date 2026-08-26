# grounded-faq-rag

A closed-domain RAG assistant for Spanish-language business FAQs, built so that it declines to answer instead of inventing prices, hours or services.

![Python](https://img.shields.io/badge/Python-3.10%2B-blue)
![License](https://img.shields.io/badge/License-MIT-green)
![Status](https://img.shields.io/badge/Status-Prototype%20(archived)-lightgrey)

## Overview

Small businesses answer the same handful of questions all day — opening hours, prices, whether the venue has parking. A generic LLM chatbot handles the phrasing well but fails the part that actually matters: if it doesn't know the price, it makes one up, and the business ends up honouring a number it never set.

This project is a retrieval-augmented assistant for a football pitch rental business that treats *refusing to answer* as the correct behaviour. A single plain-text or PDF file describes the venue; the system chunks it semantically, embeds it with a Spanish-specific model, and stores it in Qdrant. Every question is first matched against the index, and **if no chunk clears a similarity threshold the system returns a fixed "I don't have that information" message without ever calling the LLM** — which removes the hallucination path entirely and avoids paying for a generation that was going to be wrong. When context does clear the threshold, a restrictive system prompt plus two post-generation filters (language check and hedging check) guard the output. It answers in Argentine Spanish, using *voseo*, because that is how the customers write.

The architecture is multi-tenant from the start: `MultiCanchaManager` gives each venue its own Qdrant collection and its own source document, with a JSON registry, lazy loading and the ability to deactivate a venue without dropping its index — so the same deployment can serve several businesses.

**Status: prototype, no longer developed.** It was built as an attempt at a small business venture that was abandoned before reaching production. The code runs and the design is complete, but it was never load-tested, never benchmarked, and never deployed. There are no performance metrics in this repository, and none are claimed.

## Key Features

- **Abstention before generation.** A similarity gate rejects out-of-scope questions *before* the LLM call, so the model is never given the opportunity to hallucinate an answer it has no source for.
  The score comparison behind this gate was corrected during the documentation audit, following `langchain-qdrant`'s documented contract for cosine collections, where the returned value is already a similarity rather than a distance. The fix has not been exercised against a live Qdrant instance, because none was available at the time of the audit.
- **Spanish-first retrieval.** Uses `jina-embeddings-v2-base-es` rather than a multilingual default, and runs it on CPU so no GPU is needed.
- **Semantic chunking.** Splits documents at embedding-distance breakpoints instead of fixed character counts, keeping related facts (all prices, all opening hours) inside a single chunk.
- **Two output guards.** A word-boundary language check catches answers that drifted into English; a hedging check rejects answers containing uncertainty markers ("creo que", "posiblemente") and falls back to the safe message.

## Architecture

```mermaid
flowchart TD
    subgraph Ingestion
        DOC["Source document<br/>(.txt / .pdf)"]
        LOAD["TextLoader / PDFPlumberLoader"]
        CHUNK["SemanticChunker<br/>(embedding-distance breakpoints)"]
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
        GATE{"max score >=<br/>threshold?"}
        FALLBACK["Fixed message:<br/>information not available"]
        PROMPT["ChatPromptTemplate<br/>+ restrictive system prompt"]
        LLM["Cohere<br/>command-r-plus-08-2024<br/>temperature 0.3"]
        GUARD{"Language check<br/>+ hedging check"}
        ANSWER["Answer to user"]
    end

    CHUNK --> EMB --> QDRANT
    Q --> EMB
    Q --> SEARCH
    SEARCH --> QDRANT
    QDRANT --> GATE
    GATE -- no --> FALLBACK
    GATE -- yes --> PROMPT --> LLM --> GUARD
    GUARD -- fails --> FALLBACK
    GUARD -- passes --> ANSWER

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
| **LangChain** (`-cohere`, `-qdrant`, `-community`, `-experimental`) | Loaders, `SemanticChunker`, prompt templating, vector-store adapter | Avoided writing glue for each provider; `SemanticChunker` was the specific draw | Third-party (MIT) |
| **FastAPI + Uvicorn** | HTTP API | Async, automatic OpenAPI docs at `/docs`, Pydantic validation already in the stack | Third-party (MIT) |
| **pytest** | Unit tests with mocked Qdrant/Cohere | Tests the retrieval and guard logic without network calls or API spend | Third-party (MIT) |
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

The first run downloads the embedding model from Hugging Face and indexes `data/Info_cancha.txt`. Other modes:

```bash
python main.py --modo api --puerto 8000
```

API endpoints: `GET /` (status), `POST /consultar` (ask a question), `POST /cargar_archivo` (re-index a document from `data/`), `GET /salud` (health check). Interactive docs at `http://localhost:8000/docs`.

Tests (no Qdrant or API key needed — external services are mocked):

```bash
pytest
```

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
│   └── test_rag_system.py        # Unit tests with mocked Qdrant and Cohere
├── docs/
│   ├── ARCHITECTURE.md           # Deep technical dive, ADRs, known limitations
│   └── SETUP.md                  # Detailed installation and configuration
├── install_windows.py            # Windows dependency installer (ordered, avoids build errors)
├── fix_dependencies.py           # Repairs a known LangChain/HuggingFace install conflict
├── requirements.txt
├── pytest.ini
└── .env.example
```

## License

[MIT](LICENSE). No third-party code is vendored; runtime dependencies and the Hugging Face embedding model keep their own licenses.
