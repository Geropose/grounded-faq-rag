# Architecture

Technical reference for `grounded-faq-rag`: components, data flow, the decisions behind them, and what is and isn't finished.

> **Verification note.** This document was written by reading the source. The project is an archived prototype and the author no longer has access to a Docker host or a Cohere API key, so nothing here has been re-validated at runtime. Statements that depend on live behaviour are marked as such.

---

## 1. System overview

```mermaid
flowchart TB
    subgraph clients["Entry points (main.py)"]
        CLI["Interactive CLI<br/>--modo cli"]
        API["FastAPI server<br/>--modo api"]
        MGR["Multi-venue CLI<br/>--modo multi"]
    end

    subgraph core["src/rag_system.py — CanchaRAGSystem"]
        IDX["load_and_index_document()"]
        SEARCH["_search_relevant_context()"]
        ANS["answer_question()"]
        VAL["validate_response()"]
    end

    subgraph tenancy["src/multi_cancha_manager.py — MultiCanchaManager"]
        REG["canchas_config.json<br/>venue registry"]
        LAZY["lazy instantiation<br/>one system per venue"]
    end

    subgraph external["External services"]
        QD[("Qdrant<br/>localhost:6333")]
        HF["Hugging Face<br/>jina-embeddings-v2-base-es"]
        CO["Cohere API<br/>command-r-plus-08-2024"]
    end

    FS["data/*.txt · data/*.pdf"]

    CLI --> ANS
    API --> ANS
    API --> IDX
    MGR --> REG
    REG --> LAZY --> ANS

    FS --> IDX
    IDX --> HF
    IDX --> QD
    ANS --> SEARCH --> QD
    SEARCH --> HF
    ANS --> CO
    ANS --> VAL
```

---

## 2. Components

### 2.1 `main.py` — entry point *(original work)*

**Responsibility.** Argument parsing, mode dispatch, and the FastAPI application factory.

| Input | Output |
|---|---|
| CLI args: `--modo {cli,api,multi}`, `--archivo`, `--puerto` | An interactive REPL, a running Uvicorn server, or a management prompt |

`crear_servidor_api()` builds the app rather than exposing a module-level `app` object. That means `uvicorn main:app` does **not** work; the server is started with `python main.py --modo api`. The trade-off is deliberate in effect if not in intent: the factory instantiates and indexes the RAG system once at construction time, so it cannot be imported without side effects.

**Endpoints**

| Method | Path | Behaviour |
|---|---|---|
| `GET` | `/` | Status: whether the system initialised and which file is loaded |
| `POST` | `/consultar` | `{pregunta}` → `{pregunta, respuesta}`. Returns 503 if the system failed to initialise |
| `POST` | `/cargar_archivo` | Re-indexes a document. The path is resolved and confined to `data/` |
| `GET` | `/salud` | Health check that pings Qdrant; reports `healthy` or `degraded` |

### 2.2 `src/rag_system.py` — `CanchaRAGSystem` *(original work)*

The whole pipeline. Technology: LangChain, Qdrant, Cohere, sentence-transformers.

**`load_and_index_document(file_path, recreate_collection=False)`**

Input a `.txt` or `.pdf`; output an indexed Qdrant collection. Picks `PDFPlumberLoader` or `TextLoader` by extension, splits it — one chunk per non-empty line by default (`chunking="line"`), or with `SemanticChunker` (percentile breakpoint at 70) when `chunking="semantic"` — embeds, and upserts. With `recreate_collection=True` it drops and recreates the collection first — a full rebuild, not an incremental update.

**`_search_relevant_context(query, k=5)`**

Input a question; output `(combined_context, max_similarity)`. Runs `similarity_search_with_score`, keeps only the documents at or above `similarity_threshold`, and concatenates them as numbered `[Fragmento N]` blocks. The numbering is the only provenance signal passed to the model; there is no citation back to the source file or chunk offset.

**`answer_question(question)`**

The gate lives here, and it is the core design idea:

```
context, score = search(question)
if not context or score < threshold:
    return NO_INFO_MESSAGE          # the LLM is never called
...
answer = llm.invoke(prompt)
if looks_like_english(answer):      return rephrase message
if not validate_response(answer):   return NO_INFO_MESSAGE
return answer
```

Three independent chances to refuse, only one path to an answer. The first check is the important one: an out-of-scope question costs a vector search and nothing else — no tokens, no latency, no opportunity to hallucinate.

**`validate_response(response, question)`**

Rejects answers containing hedging markers (`creo que`, `posiblemente`, `tal vez`, `quizás`, `probablemente`, `supongo`, `asumo`). The reasoning: in a closed domain, an answer the model is unsure about is worse than no answer, because the user cannot tell the difference. The `question` parameter is accepted but unused — a leftover from an intended relevance check that was never written.

### 2.3 `src/multi_cancha_manager.py` — `MultiCanchaManager` *(original work)*

**Responsibility.** Serve several venues from one deployment.

Each venue gets a sanitised collection name (`cancha_{name_lowercased_underscored}`) and its own `CanchaRAGSystem`. State lives in `canchas_config.json`: collection name, source file, description, last-updated timestamp, active flag.

Two properties worth noting:

- **Lazy loading.** `consultar()` instantiates a venue's system on first use, not at startup. With a per-venue embedding model and Qdrant client, eager loading would make startup cost scale linearly with tenant count.
- **Soft deactivation.** `desactivar_cancha()` flips a flag and evicts the object from memory but leaves the Qdrant collection intact, so reactivation costs nothing. Re-indexing a document is expensive; toggling availability should not be.

### 2.4 External dependencies

| Service | Role | Failure mode |
|---|---|---|
| Qdrant (`localhost:6333`) | Vector storage and search | Constructor raises; the API factory catches it and serves 503s |
| Hugging Face | Downloads the embedding model on first run | Constructor raises; no offline fallback |
| Cohere API | Generation | Caught inside `answer_question`; the user sees the generic error message |

---

## 3. End-to-end flows

### 3.1 Indexing — **fully functional**

`data/Info_cancha.txt` → loader → line chunking (or `SemanticChunker`) → 768-dim embeddings → Qdrant upsert. Triggered on CLI startup (`recreate_collection=True`, a clean rebuild every run), on API startup (append mode), and on `POST /cargar_archivo`.

### 3.2 Single-venue query — **fully functional**

The path described in §2.2. Both the CLI and the API use it.

### 3.3 Multi-venue query — **functional, but no interface reaches it**

`MultiCanchaManager.consultar()` is implemented, tested, and correct. But `--modo multi` only opens a registration prompt: it lists registered venues and lets you add one. **There is no CLI or HTTP route that asks a question against a specific venue.** The multi-tenant layer works and nothing exposes it. This is the single largest gap in the project.

A multi-venue FastAPI app did exist (`servidor_multicancha()`) and was never wired into `main.py` — it was removed during cleanup rather than left as dead code. Restoring it as a real route is the obvious next step.

### 3.4 Calendar-based booking — **removed, never implemented**

An earlier version contained a `GoogleCalendarManager` (OAuth flow, list/create/update/delete events). It was never imported by anything, two of its four methods referenced an attribute that did not exist, and it created a calendar event as a module-level side effect on import. It was deleted during cleanup. Booking was clearly an intended direction; no working code for it ever existed.

---

## 4. Architecture Decision Records

Each ADR is tagged **[Confirmed]** when the reasoning comes from the author directly, or **[Inferred]** when it was reconstructed from the code. Inferred reasoning is a reading of the evidence, not a record of what anyone decided at the time.

### ADR-001 — Cohere as the LLM provider **[Confirmed]**

*Context.* The project started on OpenAI and Gemini; earlier internal notes documented `SECRET_KEY_OPENAI` / `SECRET_KEY_GEMINI` and evaluated `gemini-2.0-flash` and `command-r7b-12-2024`. Those notes recorded a qualitative finding: the Cohere model stayed on topic while `gemini-2.0-flash` drifted off it.

*Options.* OpenAI · Google Gemini · Cohere.

*Decision.* Cohere `command-r-plus-08-2024`, at `temperature=0.3`.

*Rationale.* Cohere had a usable free tier — decisive for an unfunded prototype — and produced better Spanish than the alternatives evaluated at the time.

*Trade-offs.* Provider lock-in through `langchain_cohere.ChatCohere`; the model is hard-coded rather than configurable. The "better Spanish" judgement was qualitative and undocumented — there is no eval set backing it, so it cannot be reproduced or defended with numbers.

### ADR-002 — Spanish-specific CPU embeddings **[Confirmed]**

*Context.* Retrieval quality depends on the embedding model handling Argentine Spanish, and the available hardware was a CPU-only laptop.

*Options.* OpenAI hosted embeddings · a multilingual model · a Spanish-specific local model.

*Decision.* `jinaai/jina-embeddings-v2-base-es`, 768-dim, `device='cpu'`, `normalize_embeddings=True`.

*Rationale.* It was Spanish-specific and small enough to run locally on CPU, which was the binding constraint.

*Trade-offs.* CPU embedding is slow — it is the bottleneck of both indexing and every query, since the question is embedded on the request path. The model is downloaded from Hugging Face at construction time, so the first run needs network access and there is no offline path. The 768 dimension is hard-coded to match, so changing the model means changing the collection config. The model also needs `trust_remote_code=True`, which runs Python code from a second Hugging Face repository; both revisions are pinned in `src/rag_system.py` (see §5.7).

### ADR-003 — Qdrant as the vector store **[Confirmed]**

*Context.* The pipeline needed a vector store with similarity scores exposed, since the abstention gate reads the score directly.

*Options.* Not systematically compared.

*Decision.* Qdrant, self-hosted via Docker, cosine distance.

*Rationale.* Stated plainly: it was the first vector database the team found and understood well enough to use. It was not benchmarked against Chroma, FAISS or pgvector.

*Trade-offs.* The choice turned out to fit — named collections map cleanly onto the per-tenant model, and scores come back directly — but it was pragmatic rather than reasoned. Cost: an extra service to run, which makes the project impossible to demo without Docker.

### ADR-004 — Refuse before generating, not after **[Inferred]**

*Context.* The business risk is a chatbot quoting a price the venue never set. Prompt instructions alone ("do not invent anything") are not enforceable.

*Options.* (a) Rely on the system prompt. (b) Always retrieve, always generate, filter the output. (c) Gate on retrieval score and skip generation entirely.

*Decision.* (c), backed by (a) and a weaker form of (b) as defence in depth.

*Rationale (inferred).* The threshold check in `answer_question` runs before the model call, and the fallback string is identical to the one the system prompt instructs the model to produce — so the deterministic path and the model path agree by construction. Skipping the call also means an out-of-scope question costs nothing.

*Trade-offs.* Sets a hard ceiling on recall: a correctly-answerable question phrased unlike its source text is refused. For this domain that is the right direction to fail in, but it makes the threshold the single most sensitive parameter in the system. It was originally tuned by hand; it is now chosen on a dev question set by a written criterion ([EVALUATION.md §4](EVALUATION.md#4-choosing-the-threshold-dev-only)), and the measured recall ceiling is real: on the test split 0 of 7 indirectly-phrased answerable questions pass the gate.

### ADR-005 — Semantic chunking over fixed-size chunking **[Inferred]**

*Context.* The knowledge base is a short, densely structured document: hours, prices, amenities, contact details, each a few lines long.

*Options.* `RecursiveCharacterTextSplitter` with a fixed size · `SemanticChunker`.

*Decision.* `SemanticChunker` from `langchain-experimental`.

*Rationale (inferred).* On a document like this a fixed window will cut a price list in half, and half a price list retrieved in isolation is exactly the input that produces a confidently wrong answer. Splitting on embedding-distance breakpoints keeps a topic together.

*Trade-offs.* It embeds every sentence just to decide where to split, which on CPU makes indexing markedly slower. It is also in `langchain-experimental` — an unstable API for a load-bearing component. And it is the least predictable part of the pipeline: chunk count depends on the document's internal structure, so it cannot be reasoned about without running it.

*Superseded by measurement.* When run, it produced 5 chunks of 258–1,821 characters for the sample document. A short question compared against a long chunk scores low whether or not the answer is inside, so on the dev question set no threshold gave both zero out-of-domain leaks and useful recall (best: 21%). One chunk per line gave 67% on dev with zero leaks and became the default; `SemanticChunker` remains available as `chunking="semantic"`. The fear behind this ADR — a fact separated from its context — did materialise, in a different form: a heading such as "Formas de pago:" ends up in a chunk without its items ([EVALUATION.md §6](EVALUATION.md#6-where-it-fails)).

### ADR-006 — One Qdrant collection per venue **[Inferred]**

*Context.* The venture intended to sell the assistant to several venues.

*Options.* One collection with a `venue` metadata filter · one collection per venue.

*Decision.* One collection per venue, registered in a JSON file.

*Rationale (inferred).* Physical isolation means a bad re-index of one venue's document cannot corrupt another's, and dropping a customer is a `delete_collection`. It also removes any chance of cross-tenant leakage in retrieval, which in this product would mean quoting one venue's prices to another's customers.

*Trade-offs.* Every venue instantiates its own embedding model in memory — the largest object in the system, duplicated per tenant, which is the main obstacle to scaling this design. A shared model instance behind the manager is the fix; it was never done. JSON as a registry has no concurrency control: two processes writing `canchas_config.json` will clobber each other.

### ADR-007 — Windows-specific installation scripts **[Inferred]**

*Context.* `install_windows.py` and `fix_dependencies.py` exist, install packages one at a time, and fall back to a CPU-only PyTorch index URL.

*Decision.* Ship ordered, fault-tolerant installers rather than rely on `pip install -r requirements.txt`.

*Rationale (inferred).* The scripts encode a specific failure: `sentence-transformers` pulling a PyTorch wheel that needs a native build toolchain on Windows. Installing NumPy first, then falling back to `--index-url https://download.pytorch.org/whl/cpu`, is a direct workaround for that.

*Trade-offs.* Two undeclared sources of truth for dependencies alongside `requirements.txt`, which drift apart. `fix_dependencies.py` had in fact drifted into being harmful: it uninstalled the `langchain` package that `rag_system.py` imports from (see §5.4).

---

## 5. Defects found and fixed during documentation

§5.1–§5.6 were found by reading the code while writing this document; §5.7 was found later, by running it. They are recorded because how they were found is more interesting than the fixes.

### 5.1 Inverted similarity ranking — *fixed, verified at runtime*

`_search_relevant_context` treated the value from `similarity_search_with_score` as a **distance** and converted it with `similarity = 1 - (distance / 2)`. With `Distance.COSINE`, `langchain-qdrant` returns Qdrant's native score, which is already a similarity — higher is better.

The conversion inverts the ranking. A perfect match scoring `1.0` becomes `0.5`, below the `0.65` threshold, and is **discarded**; an unrelated chunk scoring `0.0` becomes `1.0` and is **accepted**. The gate would have been admitting the worst matches and refusing the best ones.

It went unnoticed because the unit test encoded the same wrong assumption — it fed a low number as "low distance = high similarity" and passed. A test written from the same misunderstanding as the code confirms the misunderstanding.

The fix uses the score directly. When this section was first written it rested only on the library's documented semantics, because no Qdrant instance was available. It has since been verified against a live Qdrant (server 1.20.3): the returned score equals the cosine recomputed by hand from the stored vectors, to within 1e-7, and results come back in descending order ([evidence](evidence/QDRANT_SCORE_CHECK.md)). That run is also what exposed §5.7.

### 5.2 Language filter with a high false-positive rate — *fixed*

The English detector ran `any(char in answer for char in ['the','The','is','are','have','has'])` — substring matching, not word matching. In Spanish, `hasta` contains `has`, `disponible` and `disculpá` contain `is`, `parece` contains `are`.

"Abrimos de 14:00 **hasta** las 21:00" was therefore flagged as English, and the user got an error asking them to rephrase. Opening hours are the single most common question a venue receives, so the bug broke the primary use case while leaving the system looking functional in casual testing.

Now: word-boundary regex, requiring two distinct English markers before flagging. The threshold of two deliberately favours false negatives — an English answer slipping through is a cosmetic problem, while a refused correct answer is a broken product. Verified against sample sentences in both languages; a short English sentence with only one marker will still pass.

### 5.3 Semantic chunking effectively disabled — *fixed*

`SemanticChunker(breakpoint_threshold_type="standard_deviation", breakpoint_threshold_amount=70)`. In standard-deviation mode the parameter is a count of standard deviations (typical value: 3). `70` is the value that belongs to `percentile` mode.

At 70 standard deviations no breakpoint is ever reached, so the entire document became one chunk — meaning the whole knowledge base was passed as context on every query, and retrieval scores were computed against one giant vector. The `percentile` type was restored, keeping the intended 70.

Note the interaction with §5.1: with one chunk and an inverted score, the system could still look like it worked, because the single chunk containing everything would sometimes produce a usable answer regardless. Two bugs partially masking each other is the reason neither was caught.

### 5.4 `fix_dependencies.py` uninstalled a required package — *fixed*

The script ran `pip uninstall -y langchain`, but `rag_system.py` imports `from langchain.prompts import ChatPromptTemplate`. `requirements.txt` also omitted `langchain` (listing only `langchain-core`, `-community`, `-experimental`). The dependency-repair script broke the dependency it was run to repair. `langchain` was added to `requirements.txt` and the uninstall removed.

### 5.5 Unrestricted file path in `POST /cargar_archivo` — *fixed*

The endpoint accepted an arbitrary filesystem path and passed it to the loader, letting any caller have the server read and index any readable file on the host — with the contents then retrievable through `/consultar`. Paths are now resolved and confined to `data/`. The endpoint also dereferenced the system object without the `None` check its siblings had.

### 5.6 Smaller items — *fixed*

CORS was configured as `allow_origins=["*"]` together with `allow_credentials=True`, a combination browsers reject. `client.recreate_collection()` has been deprecated since `qdrant-client` 1.11 and was replaced with an explicit exists/delete/create. `validate_response()` was implemented and unit-tested but never called from `answer_question()` — it is now wired into the response path.

### 5.7 Embedding model loaded with random weights — *fixed, verified at runtime*

`HuggingFaceEmbeddings(model_name="jinaai/jina-embeddings-v2-base-es")` was called without `trust_remote_code=True`. The model's architecture (JinaBert, with ALiBi attention) lives as Python code in a separate Hugging Face repository, and without that flag `transformers` falls back to a generic `BertModel`. It warns that dozens of layers "are newly initialized", then proceeds. Every embedding was the output of a partly random network.

The symptom was invisible in use. The semantic chunker produced 5 chunks and retrieval asks for the top 5, so every question received the whole document as context whatever the ranking, and the model could still answer. Only the scores gave it away: "¿Cuál es la capital de Mongolia?" scored 0.59–0.66 against the venue document, **higher** than "¿Cuánto sale alquilar la cancha de fútbol 5?" at 0.55–0.59. No threshold can separate those, so the gate — the system's core idea — could not have worked at any setting.

Reading the code could not have caught this; the call looks correct. It was found by the first run that printed scores for obviously relevant and obviously absurd questions side by side ([evidence](evidence/QDRANT_SCORE_CHECK.md)). The fix passes `trust_remote_code=True` with both the model revision and the remote-code revision pinned, so no unreviewed code is downloaded later. With it, obvious questions score 0.33–0.53 and absurd ones 0.04–0.16. `transformers` is capped below 5 in `requirements.txt` because version 5 rejects the remote code's attention setting.

---

## 6. Known limitations

**Retrieval and quality**

1. **A small evaluation, on one document.** There is now a labelled question set (60 questions, dev/test) and scripts that measure the gate and the answers ([EVALUATION.md](EVALUATION.md)). It is small — one question moves a test rate by 6–14 points — and every question is about the same sample document, so it says how this system behaves on that document, not in general. The test split has also been looked at twice (disclosed in EVALUATION.md §5.1).
2. **The gate refuses most indirect questions.** The threshold (0.55, a single default in `src/rag_system.py`) was chosen on dev to let zero out-of-domain questions through, and that costs recall: on test, 0 of 7 paraphrased or slangy answerable questions pass. Formerly this item read "a hand-tuned magic number, `0.7` in the class and `0.65` in the CLI and manager"; both are gone, and on dev those values refused every answerable question.
3. **No conversational memory.** Every question is independent. "And how much for that one?" cannot work. An earlier internal note flagged this explicitly as a known weakness of the chosen model setup.
4. **No citations.** Chunks are numbered `[Fragmento N]` in the prompt but nothing is returned to the user, so an answer cannot be traced to its source line.
5. **The hedging filter is a blunt instrument.** A legitimately qualified answer ("the price *probably* changes on holidays — check with us") is discarded rather than surfaced.

**Architecture**

6. **The multi-tenant layer has no query interface** (§3.3). It is the most interesting part of the codebase and nothing can reach it.
7. **One embedding model per tenant in memory.** The single biggest scaling obstacle.
8. **JSON registry with no locking.** Concurrent writes clobber each other.
9. **Full rebuild only.** Changing one price re-indexes the whole document.
10. **The API indexes at startup**, so boot time scales with document size and a Qdrant outage at boot yields a permanently degraded process with no retry.

**Operational**

11. **No Dockerfile, no compose file, and CI covers only the evaluation harness.** The project needs Docker to run but does not ship the orchestration for it. CI runs the harness's pure-logic tests; the pipeline's own tests need the embedding model and run locally only.
12. **No structured logging, no request tracing, no token accounting** — so the cost argument for the abstention gate cannot actually be substantiated with data.
13. **Windows-only install helpers**, undeclared as such, drifting from `requirements.txt`.

## 7. What I would do differently

- **Build the eval set first.** Twenty or thirty real questions with expected answers, including the ones that *must* be refused, before tuning anything. The threshold would then be a measured choice rather than a guess, and §5.1 and §5.3 would have been caught in an afternoon instead of surviving to the archive. When the eval set was eventually built, the very first run found §5.7 — a defect that had made the gate meaningless for the project's whole life.
- **Never write a test from the same assumption as the code.** The similarity test asserted the implementation's belief about Qdrant, not Qdrant's actual contract. One integration test against a real instance would have exposed it.
- **Make the abstention path observable.** Log every refusal with its score and question. That turns the refusal rate into the product's key metric — the one number that tells you whether the threshold is set right — instead of an invisible behaviour.
- **Share one embedding model across tenants**, injected into the manager rather than constructed per system.
- **Return the retrieved chunks with the answer.** Cheap to add, and it converts "trust me" into "here's where I got it".
- **Pin dependency versions and ship a `docker-compose.yml`.** The install scripts exist because the environment was never reproducible; the scripts treat the symptom.
- **Replace the language heuristic with a real check** — a language-ID library, or simply asking for and validating structured output.
