# Setup

Installation and configuration guide for `grounded-faq-rag`.

> This is an archived prototype. These steps were reconstructed from the source and the original setup notes; they have not been re-run end to end on a clean machine. If something doesn't work, see [Troubleshooting](#troubleshooting) — most known problems are already documented there.

## Prerequisites

| Requirement | Notes |
|---|---|
| **Python 3.10+** | Developed on 3.12. |
| **Docker** | Required. Qdrant runs as a container; there is no embedded/in-memory fallback in this codebase. |
| **A Cohere API key** | Free tier is enough. Get one at [dashboard.cohere.com/api-keys](https://dashboard.cohere.com/api-keys). |
| **Internet access on first run** | The embedding model is downloaded from Hugging Face the first time the system starts. It is cached afterwards. |
| **~2 GB free disk** | Mostly PyTorch and the embedding model in the Hugging Face cache. |

No GPU is needed — embeddings are pinned to CPU.

## 1. Clone and create a virtual environment

```bash
git clone https://github.com/Geropose/grounded-faq-rag.git
cd grounded-faq-rag
python -m venv venv
```

Activate it — Windows:

```bash
venv\Scripts\activate
```

Linux / macOS:

```bash
source venv/bin/activate
```

## 2. Install dependencies

```bash
pip install -r requirements.txt
```

On Windows, `sentence-transformers` pulls in PyTorch and can fail against a wheel that requires a native build toolchain. If that happens, use the ordered installer, which installs packages one at a time and falls back to the CPU-only PyTorch index:

```bash
python install_windows.py
```

## 3. Configure environment variables

Copy the template and edit it:

```bash
cp .env.example .env
```

| Variable | Required | Description |
|---|---|---|
| `SECRET_KEY_COHERE` | Yes | Cohere API key. `CanchaRAGSystem.__init__` raises `ValueError` immediately if it is missing or empty. |

`.env` is git-ignored. There are no other secrets in this project — no OAuth client files, no service-account JSON. If you find a `token.json` or `client_secret*.json` in your working copy, it is not from this repository; `.gitignore` covers those patterns so they are never committed.

To get a key: sign in at [dashboard.cohere.com](https://dashboard.cohere.com/api-keys), create a trial key, and paste it into `.env` as `SECRET_KEY_COHERE=...`. Do not wrap it in quotes.

## 4. Start Qdrant

Pull the image once:

```bash
docker pull qdrant/qdrant
```

Run it, persisting data to a local folder (`qdrant_storage/` is git-ignored):

Linux / macOS / Git Bash:

```bash
docker run -d -p 6333:6333 -p 6334:6334 -v "$PWD/qdrant_storage:/qdrant/storage" --name qdrant-local qdrant/qdrant
```

Windows PowerShell:

```bash
docker run -d -p 6333:6333 -p 6334:6334 -v "${PWD}\qdrant_storage:/qdrant/storage" --name qdrant-local qdrant/qdrant
```

Verify it is up — the Qdrant dashboard is at `http://localhost:6333/dashboard`:

```bash
curl http://localhost:6333/collections
```

The Qdrant URL is not configurable via environment variable; it defaults to `http://localhost:6333` in the `CanchaRAGSystem` constructor. To point elsewhere, pass `qdrant_url` when instantiating.

## 5. Run

### Interactive CLI

```bash
python main.py --modo cli
```

Loads and indexes `data/Info_cancha.txt`, then opens a prompt. Type `ayuda` for example questions, `salir` to exit. Use a different knowledge base with `--archivo data/otro_archivo.txt` (`.txt` and `.pdf` are supported).

Note that CLI mode indexes with `recreate_collection=True`, so the `cancha_principal` collection is dropped and rebuilt on **every** start. That is intentional for development but means startup cost scales with document size.

### API server

```bash
python main.py --modo api --puerto 8000
```

Interactive docs at `http://localhost:8000/docs`.

> `uvicorn main:app` will **not** work. There is no module-level `app`; the application is built by a factory (`crear_servidor_api()`) that indexes the document at construction time. Start it through `main.py`.

| Method | Path | Body / params | Purpose |
|---|---|---|---|
| `GET` | `/` | — | System status |
| `POST` | `/consultar` | `{"pregunta": "..."}` | Ask a question |
| `POST` | `/cargar_archivo` | `archivo_path` (query param) | Re-index a document. Paths are confined to `data/` |
| `GET` | `/salud` | — | Health check including Qdrant connectivity |

Quick check:

```bash
curl -X POST http://localhost:8000/consultar -H "Content-Type: application/json" -d "{\"pregunta\": \"¿Cuáles son los horarios?\"}"
```

### Multi-venue mode

```bash
python main.py --modo multi
```

Lists registered venues and prompts to add one. Registrations persist to `canchas_config.json` in the project root (git-ignored).

Be aware: this mode can only **register** venues. There is no interface for querying a specific one — see [ARCHITECTURE.md §3.3](ARCHITECTURE.md#33-multi-venue-query--functional-but-no-interface-reaches-it). To query a venue you have to call `MultiCanchaManager.consultar(name, question)` from Python.

## 6. Tests

```bash
pytest
```

Unit tests mock Qdrant and Cohere, so they need neither Docker nor an API key. Run from the project root — `pytest.ini` sets `testpaths`, and the import of `src.` depends on the root being the working directory.

One test is marked `integration` and requires a live Qdrant; it skips itself automatically if it cannot connect. To run only the fast tests:

```bash
pytest -m "not integration"
```

Coverage:

```bash
pytest --cov=src
```

## Troubleshooting

**`ValueError: SECRET_KEY_COHERE no encontrada en las variables de entorno`**
`.env` is missing, is not in the directory you launched from, or the variable is empty. `load_dotenv()` looks from the current working directory — run from the project root.

**Connection refused on port 6333**
Qdrant is not running. On Windows, Docker Desktop must be fully started before `docker run` will work. Check with `docker ps` and restart with `docker start qdrant-local`.

**`ImportError` on `langchain.prompts` or `HuggingFaceEmbeddings`**
The LangChain packages are split across several distributions and are easy to get into a conflicting state. Run:

```bash
python fix_dependencies.py
```

It reinstalls the base packages in a working order and reports which imports resolve. Note that `requirements.txt` deliberately includes the base `langchain` package — `src/rag_system.py` imports `ChatPromptTemplate` from it. Do not uninstall it.

**First run hangs for a long time**
It is downloading `jinaai/jina-embeddings-v2-base-es` and its pinned remote code from Hugging Face, then embedding every line of the document on CPU. Subsequent runs use the cached model but still re-embed the document in CLI mode. With `chunking="semantic"` indexing is slower, because every sentence is embedded to decide chunk boundaries.

**The assistant refuses questions it should be able to answer**
Expected for indirectly phrased questions: the default threshold (0.55) was chosen to let no out-of-domain question through on the evaluation set, and on the test split it refuses most paraphrased questions ([EVALUATION.md](EVALUATION.md)). It was chosen for `data/Info_cancha.txt`; with a different document, re-run the gate evaluation rather than guess. To trade safety for recall anyway: `CanchaRAGSystem(similarity_threshold=0.5)`.

**Log says "Some weights of BertModel were not initialized"**
The embedding model was loaded without its remote code, and its scores are meaningless ([ARCHITECTURE.md §5.7](ARCHITECTURE.md#57-embedding-model-loaded-with-random-weights--fixed-verified-at-runtime)). `src/rag_system.py` passes `trust_remote_code=True`; check that `transformers` is below 5, as `requirements.txt` requires.

**Answers come back as "hubo un error... ¿Podrías reformularla?"**
That is the language guard rejecting the model's output. If it fires on valid Spanish, the heuristic in `_looks_like_english` is misfiring — it requires two distinct English word matches, so this should be rare.
