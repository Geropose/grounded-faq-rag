"""
Eval del gate de abstención, sin LLM.

Para cada pregunta de evals/questions.jsonl guarda el score máximo que devuelve
Qdrant (crudo) y, aparte, la decisión del gate por umbral y su comparación con
la etiqueta (normalizado). No llama a Cohere.

Tres modos, en este orden:

    python scripts/eval_gate.py dev --chunking <estrategia>
        Indexa el documento con esa estrategia de chunking, barre el umbral de
        0.30 a 0.90 (paso 0.05) sobre el split dev y genera tabla y gráfico.
        Se corre una vez por cada estrategia de evals.pinned_embeddings.CHUNKINGS.

    python scripts/eval_gate.py select
        Elige (chunking, umbral) entre todos los barridos de dev, con el
        criterio de evals/gate_metrics. No mira test.

    python scripts/eval_gate.py test
        Corre UNA vez sobre test con la configuración elegida. Se niega a pisar
        un resultado de test existente salvo con --force.

Salidas en evals/results/:
    <chunking>/gate_scores_<split>.jsonl   crudo: score máximo y top-k por pregunta
    <chunking>/gate_sweep_dev.json / .md   normalizado: métricas por umbral
    <chunking>/gate_sweep_dev.png          curva
    selection.json / .md                   configuración elegida en dev
    <chunking>/gate_test.json / .md        normalizado: resultado en test

Requiere Qdrant en http://localhost:6333 (ver docs/SETUP.md).
"""

import argparse
import json
import sys
from datetime import datetime, timezone
from importlib.metadata import version
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from evals.gate_metrics import (  # noqa: E402
    CONFIG_TIEBREAK, GROUPS, SELECTION_CRITERION, SweepRow, evaluate, gate_passes,
    select_config, select_threshold, sweep, thresholds,
)
from evals.pinned_embeddings import CHUNKINGS  # noqa: E402

QUESTIONS = ROOT / "evals" / "questions.jsonl"
RESULTS = ROOT / "evals" / "results"
COLLECTION = "eval_gate_cancha"
K = 5  # mismo k que CanchaRAGSystem._search_relevant_context


def load_questions(split: str) -> list:
    rows = [json.loads(l) for l in QUESTIONS.read_text(encoding="utf-8").splitlines() if l.strip()]
    return [r for r in rows if r["split"] == split]


def score_questions(questions: list, qdrant_url: str, chunking: str) -> tuple:
    """Indexa el documento y devuelve (registros crudos, metadatos del índice)."""
    from evals.pinned_embeddings import build_rag
    from src.rag_system import JINA_CODE_REVISION, JINA_MODEL_REVISION

    rag = build_rag(COLLECTION, qdrant_url=qdrant_url, index=True, chunking=chunking)
    n_chunks = rag.client.count(COLLECTION).count

    records = []
    for q in questions:
        results = rag.vector_store.similarity_search_with_score(q["question"], k=K)
        top = [
            {"score": float(s), "point_id": str(d.metadata.get("_id")),
             "chunk_preview": d.page_content[:80].replace("\n", " ")}
            for d, s in results
        ]
        records.append({
            "id": q["id"], "split": q["split"], "group": q["group"], "subtype": q["subtype"],
            "question": q["question"],
            "max_score": max((t["score"] for t in top), default=0.0),
            "top_k": top,
        })

    meta = {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "collection": COLLECTION, "chunking": chunking, "n_chunks": n_chunks, "k": K,
        "embeddings": {"model": "jinaai/jina-embeddings-v2-base-es", "trust_remote_code": True,
                       "model_revision": JINA_MODEL_REVISION, "code_revision": JINA_CODE_REVISION},
        "versions": {p: version(p) for p in ("langchain-qdrant", "qdrant-client", "langchain-experimental",
                                             "sentence-transformers", "transformers", "torch")},
    }
    return records, meta


def write_jsonl(path: Path, records: list) -> None:
    path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in records), encoding="utf-8")


def sweep_table_md(rows) -> str:
    lines = [
        "| umbral | answerable pasan | hard pasan | recall contestables | abst. incorrecta | OOD rechazadas (abst. correcta) | OOD pasan (resp. incorrecta) |",
        "|---|---|---|---|---|---|---|",
    ]
    for r in rows:
        lines.append(
            f"| {r.threshold:.2f} | {r.answerable_passed}/{r.answerable_total} | {r.hard_passed}/{r.hard_total} "
            f"| {r.recall:.0%} | {r.wrong_abstentions} | {r.ood_refused}/{r.ood_total} | {r.ood_passed}/{r.ood_total} |"
        )
    return "\n".join(lines)


def errors_md(records: list, threshold: float) -> str:
    lines = ["| id | grupo | score máx | decisión | pregunta |", "|---|---|---|---|---|"]
    for r in sorted(records, key=lambda r: (r["group"], -r["max_score"])):
        passed = gate_passes(r["max_score"], threshold)
        wrong = passed if r["group"] == "out_of_domain" else not passed
        if wrong:
            lines.append(f"| {r['id']} | {r['group']} | {r['max_score']:.3f} | "
                         f"{'pasa' if passed else 'rechaza'} | {r['question']} |")
    return "\n".join(lines) if len(lines) > 2 else "_Ninguno._"


def plot(records: list, rows, chosen: float, path: Path) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    # Paleta categórica de referencia (dataviz), slots 1-3 en orden fijo.
    colors = {"answerable": "#257de0", "answerable_hard": "#f47230", "out_of_domain": "#00b894"}
    labels = {"answerable": "answerable", "answerable_hard": "answerable_hard", "out_of_domain": "out_of_domain"}
    ink, ink2, grid = "#191919", "#666666", "#e6e6e6"

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 4.6), gridspec_kw={"width_ratios": [1, 1.3]})
    for ax in (ax1, ax2):
        for s in ("top", "right"):
            ax.spines[s].set_visible(False)
        for s in ("left", "bottom"):
            ax.spines[s].set_color(ink2)
        ax.tick_params(colors=ink2)
        ax.grid(axis="y" if ax is ax2 else "x", color=grid, linewidth=0.8)
        ax.set_axisbelow(True)

    # Panel 1: score máximo por pregunta, por grupo.
    for i, g in enumerate(GROUPS):
        ys = sorted(r["max_score"] for r in records if r["group"] == g)
        jitter = [(j % 5 - 2) * 0.06 for j in range(len(ys))]
        ax1.scatter(ys, [i + d for d in jitter], s=46, color=colors[g], edgecolor="white", linewidth=1.5, zorder=3)
    ax1.axvline(chosen, color=ink, linewidth=1.5, linestyle="--", zorder=2)
    ax1.text(chosen, len(GROUPS) - 0.45, f" umbral elegido {chosen:.2f}", color=ink, fontsize=9, va="bottom")
    ax1.set_yticks(range(len(GROUPS)), [labels[g] for g in GROUPS], color=ink)
    ax1.set_ylim(-0.6, len(GROUPS) - 0.2)
    ax1.set_xlabel("score máximo (similitud coseno)", color=ink2)
    ax1.set_title("Score máximo por pregunta (dev)", color=ink, loc="left", fontsize=11)

    # Panel 2: qué fracción pasa el gate, por grupo, según el umbral.
    ts = [r.threshold for r in rows]
    series = {
        "answerable": [r.answerable_passed / r.answerable_total for r in rows],
        "answerable_hard": [r.hard_passed / r.hard_total for r in rows],
        "out_of_domain": [r.ood_passed / r.ood_total for r in rows],
    }
    for g in GROUPS:
        ax2.plot(ts, series[g], color=colors[g], linewidth=2, marker="o", markersize=5,
                 markeredgecolor="white", markeredgewidth=1.2, label=labels[g])
        ax2.annotate(labels[g], (ts[0], series[g][0]), xytext=(-6, 0), textcoords="offset points",
                     ha="right", va="center", fontsize=9, color=ink)
    ax2.axvline(chosen, color=ink, linewidth=1.5, linestyle="--")
    ax2.set_xlim(ts[0] - 0.13, ts[-1] + 0.02)
    ax2.set_ylim(-0.03, 1.05)
    ax2.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0))
    ax2.set_xlabel("umbral", color=ink2)
    ax2.set_title("Fracción que pasa el gate (OOD: respuesta incorrecta)", color=ink, loc="left", fontsize=11)
    ax2.legend(frameon=False, fontsize=9, loc="upper right", labelcolor=ink)

    fig.tight_layout()
    fig.savefig(path, dpi=150, facecolor="white")
    plt.close(fig)


def run_dev(args) -> int:
    out_dir = RESULTS / args.chunking
    out_dir.mkdir(parents=True, exist_ok=True)
    questions = load_questions("dev")
    records, meta = score_questions(questions, args.qdrant_url, args.chunking)
    write_jsonl(out_dir / "gate_scores_dev.jsonl", records)

    rows = sweep(records, thresholds())
    chosen = select_threshold(rows)

    out = {
        **meta, "split": "dev", "n_questions": len(records),
        "selection_criterion": SELECTION_CRITERION,
        "selected_threshold": chosen.threshold,
        "selected": chosen.as_dict(),
        "sweep": [r.as_dict() for r in rows],
    }
    (out_dir / "gate_sweep_dev.json").write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    plot(records, rows, chosen.threshold, out_dir / "gate_sweep_dev.png")

    md = [
        f"# Gate sweep — dev — chunking `{args.chunking}`", "",
        f"Generado por `scripts/eval_gate.py dev --chunking {args.chunking}` el {meta['generated_at']}. "
        f"{len(records)} preguntas, {meta['n_chunks']} chunks, k={K}.", "",
        "## Criterio", "", SELECTION_CRITERION, "",
        f"**Mejor umbral para este chunking: {chosen.threshold:.2f}**", "",
        "## Barrido", "", sweep_table_md(rows), "",
        f"## Errores con umbral {chosen.threshold:.2f}", "", errors_md(records, chosen.threshold), "",
        "![curva](gate_sweep_dev.png)", "",
    ]
    (out_dir / "gate_sweep_dev.md").write_text("\n".join(md), encoding="utf-8")

    print(f"chunking={args.chunking} n_chunks={meta['n_chunks']}")
    print(sweep_table_md(rows))
    print(f"\nMejor umbral: {chosen.threshold:.2f}  recall={chosen.recall:.0%} leaks={chosen.wrong_answers}")
    return 0


def run_select(args) -> int:
    """Elige (chunking, umbral) mirando solo los barridos de dev."""
    rows_by_config = {}
    for c in CHUNKINGS:
        path = RESULTS / c / "gate_sweep_dev.json"
        if not path.exists():
            print(f"Falta {path}: corré `eval_gate.py dev --chunking {c}`.")
            return 1
        rows_by_config[c] = [SweepRow(**{k: r[k] for k in SweepRow.__dataclass_fields__})
                             for r in json.loads(path.read_text(encoding="utf-8"))["sweep"]]
    chunking, row = select_config(rows_by_config, CHUNKINGS)
    best = {c: select_threshold(rows) for c, rows in rows_by_config.items()}
    out = {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "split": "dev", "candidates": list(CHUNKINGS),
        "selection_criterion": SELECTION_CRITERION + " " + CONFIG_TIEBREAK,
        "selected_chunking": chunking, "selected_threshold": row.threshold, "selected": row.as_dict(),
        "best_per_chunking": {c: r.as_dict() for c, r in best.items()},
    }
    (RESULTS / "selection.json").write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")

    lines = ["| chunking | mejor umbral | answerable pasan | hard pasan | recall | OOD pasan |",
             "|---|---|---|---|---|---|"]
    for c, r in best.items():
        mark = " **(elegido)**" if c == chunking else ""
        lines.append(f"| `{c}`{mark} | {r.threshold:.2f} | {r.answerable_passed}/{r.answerable_total} "
                     f"| {r.hard_passed}/{r.hard_total} | {r.recall:.0%} | {r.ood_passed}/{r.ood_total} |")
    md = ["# Selección de chunking y umbral (solo dev)", "",
          f"Generado por `scripts/eval_gate.py select` el {out['generated_at']}.", "",
          "## Criterio", "", out["selection_criterion"], "",
          "\n".join(lines), "",
          f"**Elegido: `{chunking}` con umbral {row.threshold:.2f}.**", ""]
    (RESULTS / "selection.md").write_text("\n".join(md), encoding="utf-8")
    print("\n".join(lines))
    print(f"Elegido: {chunking} @ {row.threshold:.2f}")
    return 0


def run_test(args) -> int:
    sel_path = RESULTS / "selection.json"
    if not sel_path.exists():
        print("Falta selection.json: corré primero `eval_gate.py select`.")
        return 1
    sel = json.loads(sel_path.read_text(encoding="utf-8"))
    chunking, threshold = sel["selected_chunking"], sel["selected_threshold"]
    out_dir = RESULTS / chunking
    out_path = out_dir / "gate_test.json"
    if out_path.exists() and not args.force:
        print(f"{out_path} ya existe. Test se corre una sola vez; usá --force solo si sabés por qué.")
        return 1

    questions = load_questions("test")
    records, meta = score_questions(questions, args.qdrant_url, chunking)
    write_jsonl(out_dir / "gate_scores_test.jsonl", records)

    row = evaluate(records, threshold)
    decisions = [
        {"id": r["id"], "group": r["group"], "max_score": round(r["max_score"], 4),
         "gate": "pass" if gate_passes(r["max_score"], threshold) else "refuse"}
        for r in records
    ]
    out = {**meta, "split": "test", "n_questions": len(records), "threshold": threshold,
           "threshold_source": "selection.json", "result": row.as_dict(), "decisions": decisions}
    out_path.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")

    md = [
        f"# Gate — test — chunking `{chunking}`", "",
        f"Generado por `scripts/eval_gate.py test` el {meta['generated_at']}, con chunking `{chunking}` y "
        f"umbral {threshold:.2f} elegidos en dev. {len(records)} preguntas, {meta['n_chunks']} chunks.", "",
        sweep_table_md([row]), "",
        "## Errores", "", errors_md(records, threshold), "",
    ]
    (out_dir / "gate_test.md").write_text("\n".join(md), encoding="utf-8")
    print(sweep_table_md([row]))
    print(f"Errores:\n{errors_md(records, threshold)}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("dev", "select", "test"))
    parser.add_argument("--chunking", choices=CHUNKINGS, default="semantic")
    parser.add_argument("--qdrant-url", default="http://localhost:6333")
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    RESULTS.mkdir(parents=True, exist_ok=True)
    return {"dev": run_dev, "select": run_select, "test": run_test}[args.mode](args)


if __name__ == "__main__":
    raise SystemExit(main())
