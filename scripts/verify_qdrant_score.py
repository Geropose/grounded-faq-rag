"""
Verificación en runtime del score que devuelve langchain-qdrant.

Pregunta que responde: con una colección Qdrant configurada con
Distance.COSINE, ¿el valor de `similarity_search_with_score` es una
similitud (mayor = mejor) o una distancia (menor = mejor)?

Método:
1. Indexa data/Info_cancha.txt usando el mismo código del sistema
   (CanchaRAGSystem.load_and_index_document), en una colección aparte.
2. Corre 3 preguntas obvias (la respuesta está en el documento) y 3 absurdas.
3. Para cada resultado, recalcula a mano el coseno entre el embedding de la
   pregunta y el vector guardado en Qdrant, y lo compara con el score.

No llama al LLM. CanchaRAGSystem exige SECRET_KEY_COHERE en el constructor;
si no hay una, se usa un valor de relleno: construir ChatCohere no hace
ninguna llamada de red, y este script nunca invoca al modelo.

Uso:
    python scripts/verify_qdrant_score.py [--qdrant-url URL] [--out PATH]
"""

import argparse
import json
import os
import sys
from datetime import datetime, timezone
from importlib.metadata import version
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

os.environ.setdefault("SECRET_KEY_COHERE", "placeholder-not-used")

from src.rag_system import (  # noqa: E402
    CanchaRAGSystem, JINA_CODE_REVISION, JINA_MODEL_REVISION,
)

COLLECTION = "verify_score_cancha"

# Las revisiones fijadas viven en src/rag_system.py. Con trust_remote_code=True,
# transformers ejecuta el modelado de JinaBert que vive en otro repo de Hugging
# Face; fijar ambos commits evita que se baje código nuevo sin revisar. El
# código de d7eb81eb se revisó el 2026-12-02: solo importa
# torch/transformers/numpy, sin red, subprocess, exec ni pickle.
#
# Este script es la evidencia de la Fase 0 y se corrió sobre el chunking
# semántico, que era el del sistema en ese momento; se mantiene así para que
# sea reproducible.
CHUNKING = "semantic"
DOC_PATH = ROOT / "data" / "Info_cancha.txt"

OBVIOUS = [
    "¿Cuánto sale alquilar la cancha de fútbol 5?",
    "¿En qué horario abren los sábados?",
    "¿Los vestuarios tienen duchas con agua caliente?",
]
ABSURD = [
    "¿Cuál es la capital de Mongolia?",
    "Pasame una receta de lasaña de verdura",
    "¿Cómo se calcula la derivada de x al cuadrado?",
]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--qdrant-url", default="http://localhost:6333")
    parser.add_argument("--out", default=None,
                        help="default: docs/evidence/qdrant_score_check_<embeddings>.json")
    parser.add_argument("--k", type=int, default=5)
    parser.add_argument(
        "--embeddings",
        choices=("as-is", "trust-remote-code"),
        default="as-is",
        help="as-is: carga el modelo como lo hacía src/rag_system.py antes de la "
             "Fase 4, sin trust_remote_code (transformers usa un BertModel genérico). "
             "trust-remote-code: la carga actual de src/rag_system.py, con la "
             "arquitectura JinaBert y las revisiones fijadas.",
    )
    args = parser.parse_args()

    import src.rag_system as rs
    base_cls = rs.HuggingFaceEmbeddings
    if args.embeddings == "as-is":
        def legacy(**kw):
            # Reproduce la carga vieja: solo device, sin código remoto ni revisiones.
            kw["model_kwargs"] = {"device": kw.get("model_kwargs", {}).get("device", "cpu")}
            return base_cls(**kw)

        rs.HuggingFaceEmbeddings = legacy

    try:
        rag = CanchaRAGSystem(collection_name=COLLECTION, qdrant_url=args.qdrant_url,
                              chunking=CHUNKING)
    finally:
        rs.HuggingFaceEmbeddings = base_cls
    rag.load_and_index_document(str(DOC_PATH), recreate_collection=True)

    info = rag.client.get_collection(COLLECTION)
    distance = str(info.config.params.vectors.distance)
    points, _ = rag.client.scroll(COLLECTION, limit=1000, with_vectors=True, with_payload=True)
    stored = {str(p.id): np.asarray(p.vector, dtype=float) for p in points}
    norms = [float(np.linalg.norm(v)) for v in stored.values()]

    rows = []
    for group, questions in (("obvious", OBVIOUS), ("absurd", ABSURD)):
        for q in questions:
            qvec = np.asarray(rag.embeddings.embed_query(q), dtype=float)
            results = rag.vector_store.similarity_search_with_score(q, k=args.k)
            hits = []
            for doc, score in results:
                pid = str(doc.metadata.get("_id"))
                v = stored[pid]
                manual_cos = float(qvec @ v / (np.linalg.norm(qvec) * np.linalg.norm(v)))
                hits.append({
                    "point_id": pid,
                    "langchain_score": float(score),
                    "manual_cosine": manual_cos,
                    "abs_diff": abs(float(score) - manual_cos),
                    "chunk_preview": doc.page_content[:90].replace("\n", " "),
                })
            rows.append({
                "group": group,
                "question": q,
                "max_score": max(h["langchain_score"] for h in hits) if hits else None,
                "hits": hits,
            })

    obvious_min = min(r["max_score"] for r in rows if r["group"] == "obvious")
    absurd_max = max(r["max_score"] for r in rows if r["group"] == "absurd")
    max_diff = max(h["abs_diff"] for r in rows for h in r["hits"])
    scores_sorted_desc = all(
        [h["langchain_score"] for h in r["hits"]] == sorted((h["langchain_score"] for h in r["hits"]), reverse=True)
        for r in rows
    )

    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "versions": {
            pkg: version(pkg)
            for pkg in ("langchain-qdrant", "qdrant-client", "langchain-experimental",
                        "sentence-transformers", "transformers", "torch")
        },
        "embeddings_load": args.embeddings,
        "pinned_revisions": (
            {"model": JINA_MODEL_REVISION, "code": JINA_CODE_REVISION}
            if args.embeddings == "trust-remote-code" else None
        ),
        "embedding_model_class": type(rag.embeddings.client[0].auto_model).__name__,
        "qdrant_server": args.qdrant_url,
        "collection": COLLECTION,
        "collection_distance": distance,
        "n_chunks": len(stored),
        "stored_vector_norms": {"min": min(norms), "max": max(norms)},
        "k": args.k,
        "checks": {
            "score_equals_manual_cosine_max_abs_diff": max_diff,
            "results_sorted_by_score_descending": scores_sorted_desc,
            "min_top_score_obvious": obvious_min,
            "max_top_score_absurd": absurd_max,
            "obvious_all_above_absurd": obvious_min > absurd_max,
        },
        "questions": rows,
    }

    out = Path(args.out or ROOT / "docs" / "evidence" / f"qdrant_score_check_{args.embeddings}.json")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"distance={distance} chunks={len(stored)} norms={min(norms):.4f}..{max(norms):.4f}")
    for r in rows:
        print(f"[{r['group']:7}] max={r['max_score']:.4f}  {r['question']}")
    print(json.dumps(report["checks"], indent=2))
    print(f"-> {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
