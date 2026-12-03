"""
Eval de respuestas, con LLM (gasta la clave de Cohere).

Corre el pipeline completo (CanchaRAGSystem.answer_question, sin cambios) con
la configuración elegida en dev por scripts/eval_gate.py (chunking y umbral de
evals/results/selection.json). Las preguntas que el gate rechaza no llaman al
modelo y no cuestan nada; se registran igual.

Para separar la salida cruda del modelo de lo que ve el usuario, el modelo se
envuelve en un proxy que guarda la respuesta, los tokens y la latencia antes
de que actúen los filtros de idioma y de frases de duda.

Uso:
    python scripts/eval_answers.py --split test
    python scripts/eval_answers.py --split dev
    python scripts/eval_answers.py --split test --from-saved   # sin Qdrant ni Cohere: rehace el resumen

Salidas en evals/results/answers/:
    answers_raw_<split>.jsonl      crudo: contexto, salida del modelo, respuesta final, tokens, latencia
    answers_scored_<split>.jsonl   normalizado: qué pasó en el pipeline y veredicto por pregunta
    answers_<split>.json / .md     resumen
"""

import argparse
import json
import sys
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from statistics import median

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from evals.answer_metrics import (  # noqa: E402
    PRICE_INPUT_PER_M, PRICE_OUTPUT_PER_M, classify, contains_key, cost_usd, end_to_end, score,
)

QUESTIONS = ROOT / "evals" / "questions.jsonl"
RESULTS = ROOT / "evals" / "results"
OUT = RESULTS / "answers"
COLLECTION = "eval_answers_cancha"


class RecordingModel:
    """Envuelve al chat model: guarda salida cruda, tokens y latencia de la última llamada."""

    def __init__(self, inner):
        self.inner = inner
        self.reset()

    def reset(self):
        self.called = False
        self.raw = None
        self.latency_s = None
        self.input_tokens = None
        self.output_tokens = None
        self.exception = None

    def invoke(self, messages, *a, **kw):
        self.called = True
        t0 = time.perf_counter()
        try:
            resp = self.inner.invoke(messages, *a, **kw)
        except Exception as e:  # answer_question la atrapa y devuelve ERROR_MESSAGE
            self.exception = f"{type(e).__name__}: {e}"
            raise
        finally:
            self.latency_s = time.perf_counter() - t0
        self.raw = resp.content
        usage = getattr(resp, "usage_metadata", None) or {}
        meta = (getattr(resp, "response_metadata", None) or {}).get("token_count", {}) or {}
        self.input_tokens = usage.get("input_tokens", meta.get("input_tokens"))
        self.output_tokens = usage.get("output_tokens", meta.get("output_tokens"))
        return resp


def read_jsonl(path: Path) -> list:
    return [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--split", choices=("dev", "test"), required=True)
    parser.add_argument("--qdrant-url", default="http://localhost:6333")
    parser.add_argument("--sleep", type=float, default=3.5,
                        help="pausa entre llamadas al modelo (las claves trial tienen límite por minuto)")
    parser.add_argument("--from-saved", action="store_true",
                        help="no llama a Qdrant ni a Cohere: recalcula el resumen (.json/.md) desde "
                             "answers_raw_<split>.jsonl y answers_scored_<split>.jsonl ya guardados")
    args = parser.parse_args()

    if args.from_saved:
        prev = json.loads((OUT / f"answers_{args.split}.json").read_text(encoding="utf-8"))
        raw_rows = read_jsonl(OUT / f"answers_raw_{args.split}.jsonl")
        scored_rows = read_jsonl(OUT / f"answers_scored_{args.split}.jsonl")
        run_meta = {k: prev[k] for k in ("generated_at", "model", "chunking", "threshold")}
        write_summary(args.split, raw_rows, scored_rows, run_meta)
        return 0

    sel = json.loads((RESULTS / "selection.json").read_text(encoding="utf-8"))
    chunking, threshold = sel["selected_chunking"], sel["selected_threshold"]

    from evals.pinned_embeddings import build_rag
    rag = build_rag(COLLECTION, qdrant_url=args.qdrant_url, index=True, need_llm=True, chunking=chunking)
    rag.similarity_threshold = threshold
    model_name = rag.model.model
    rec = RecordingModel(rag.model)
    rag.model = rec

    questions = [json.loads(l) for l in QUESTIONS.read_text(encoding="utf-8").splitlines() if l.strip()]
    questions = [q for q in questions if q["split"] == args.split]

    OUT.mkdir(parents=True, exist_ok=True)
    raw_rows, scored_rows = [], []
    for q in questions:
        rec.reset()
        context, max_score = rag._search_relevant_context(q["question"])
        t0 = time.perf_counter()
        final = rag.answer_question(q["question"])
        total_latency = time.perf_counter() - t0

        raw_rows.append({
            "id": q["id"], "split": q["split"], "group": q["group"], "question": q["question"],
            "max_score": max_score, "context": context if rec.called else None,
            "model_called": rec.called, "raw_output": rec.raw, "final_answer": final,
            "exception": rec.exception, "input_tokens": rec.input_tokens, "output_tokens": rec.output_tokens,
            "model_latency_s": rec.latency_s, "total_latency_s": total_latency,
        })
        outcome = classify(rec.raw if rec.called else None, final)
        scored_rows.append({
            "id": q["id"], "group": q["group"], "subtype": q["subtype"], "passed_gate": rec.called,
            "outcome": outcome,
            "key_in_raw": contains_key(rec.raw or "", q["key_variants"]) if q["key_variants"] else None,
            "key_in_final": contains_key(final, q["key_variants"]) if q["key_variants"] else None,
            "verdict": score(q["group"], outcome, final, q["key_variants"]) if rec.called else "gate_refused",
            "cost_usd": cost_usd(rec.input_tokens, rec.output_tokens) if rec.called else 0.0,
        })
        s = scored_rows[-1]
        print(f"{q['id']} gate={'pass' if rec.called else 'refuse'} {s['outcome']:15} {s['verdict']}")
        if rec.called:
            time.sleep(args.sleep)

    def dump(name, rows):
        (OUT / name).write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")

    dump(f"answers_raw_{args.split}.jsonl", raw_rows)
    dump(f"answers_scored_{args.split}.jsonl", scored_rows)

    run_meta = {"generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                "model": model_name, "chunking": chunking, "threshold": threshold}
    write_summary(args.split, raw_rows, scored_rows, run_meta)
    return 0


def write_summary(split: str, raw_rows: list, scored_rows: list, run_meta: dict) -> None:
    """Escribe answers_<split>.json y .md a partir de las filas por pregunta."""
    generated_at, model_name = run_meta["generated_at"], run_meta["model"]
    chunking, threshold = run_meta["chunking"], run_meta["threshold"]
    called = [(r, s) for r, s in zip(raw_rows, scored_rows) if r["model_called"]]
    ans = [s for _, s in called if s["group"] != "out_of_domain"]
    ood = [s for _, s in called if s["group"] == "out_of_domain"]
    lat = [r["model_latency_s"] for r, _ in called if r["model_latency_s"] is not None]
    costs = [s["cost_usd"] for _, s in called if s["cost_usd"] is not None]
    summary = {
        "generated_at": generated_at,
        "summary_written_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "split": split, "model": model_name, "chunking": chunking, "threshold": threshold,
        "n_questions": len(scored_rows), "n_passed_gate": len(called),
        # Gate + modelo + guards, sobre todas las preguntas del split.
        "end_to_end": end_to_end(scored_rows),
        "answerable_passed_gate": len(ans),
        "answerable_verdicts": dict(Counter(s["verdict"] for s in ans)),
        "key_accuracy": (sum(s["verdict"] == "correct" for s in ans) / len(ans)) if ans else None,
        "ood_passed_gate": len(ood),
        "ood_verdicts": dict(Counter(s["verdict"] for s in ood)),
        "outcomes": dict(Counter(s["outcome"] for _, s in called)),
        "language_guard_blocks": sum(s["outcome"] == "language_guard" for _, s in called),
        "hedging_guard_blocks": sum(s["outcome"] == "hedging_guard" for _, s in called),
        "latency_s": {"median": median(lat), "max": max(lat)} if lat else None,
        "cost_usd": {"total": sum(costs), "per_question_mean": sum(costs) / len(costs),
                     "price_per_m": {"input": PRICE_INPUT_PER_M, "output": PRICE_OUTPUT_PER_M},
                     "note": "estimación con precio de lista, no factura"} if costs else None,
        "tokens_missing": sum(r["input_tokens"] is None for r, _ in called),
    }
    (OUT / f"answers_{split}.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")

    e2e = summary["end_to_end"]
    a_all, o = e2e["answerable_all"], e2e["out_of_domain"]
    md = [f"# Respuestas — {split}", "",
          f"Generado por `scripts/eval_answers.py --split {split}` el {generated_at}"
          f" (resumen escrito el {summary['summary_written_at']}). "
          f"Modelo `{model_name}`, chunking `{chunking}`, umbral {threshold:.2f}.", "",
          "## De punta a punta (gate + modelo + guards, todas las preguntas del split)", "",
          f"- Contestables con el dato correcto: {a_all['correct']}/{a_all['total']} "
          f"(answerable {e2e['answerable']['correct']}/{e2e['answerable']['total']}, "
          f"answerable_hard {e2e['answerable_hard']['correct']}/{e2e['answerable_hard']['total']})",
          f"- Fuera de dominio que terminaron sin dato: {o['no_answer']}/{o['total']} "
          f"(gate {o['stopped_by_gate']}, modelo {o['model_abstained']}, guard {o['blocked_by_guard']}; "
          f"respondidas, a revisar a mano: {o['answered_needs_review']})", "",
          "## Por pregunta", "",
          "| id | grupo | gate | qué pasó | veredicto | dato en salida cruda | latencia (s) | respuesta final |",
          "|---|---|---|---|---|---|---|---|"]
    for r, s in zip(raw_rows, scored_rows):
        fa = (r["final_answer"] or "").replace("\n", " ").replace("|", "\\|")
        lat_s = f"{r['model_latency_s']:.2f}" if r["model_latency_s"] is not None else ""
        md.append(f"| {r['id']} | {r['group']} | {'pasa' if r['model_called'] else 'rechaza'} | {s['outcome']} "
                  f"| {s['verdict']} | {s['key_in_raw'] if s['key_in_raw'] is not None else ''} | {lat_s} "
                  f"| {fa[:160]} |")
    md += ["", "```json", json.dumps({k: v for k, v in summary.items()
                                      if k not in ("generated_at", "summary_written_at")},
                                     ensure_ascii=False, indent=2), "```", ""]
    (OUT / f"answers_{split}.md").write_text("\n".join(md), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    raise SystemExit(main())
