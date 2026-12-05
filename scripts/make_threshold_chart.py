"""
Regenera el gráfico del barrido de umbral para el README
(docs/img/threshold_sweep_dev.png).

Usa los scores de dev ya guardados por scripts/eval_gate.py para la
configuración elegida (evals/results/selection.json) y la misma función de
gráfico (eval_gate.plot), con el umbral elegido marcado. No necesita Qdrant ni
Cohere. Antes de dibujar, verifica que el barrido recalculado coincide con el
publicado en gate_sweep_dev.json.

Uso:
    python scripts/make_threshold_chart.py
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from eval_gate import plot  # noqa: E402
from evals.gate_metrics import sweep, thresholds  # noqa: E402

RESULTS = ROOT / "evals" / "results"
OUT = ROOT / "docs" / "img" / "threshold_sweep_dev.png"


def main() -> int:
    sel = json.loads((RESULTS / "selection.json").read_text(encoding="utf-8"))
    chunking, chosen = sel["selected_chunking"], sel["selected_threshold"]
    d = RESULTS / chunking
    text = (d / "gate_scores_dev.jsonl").read_text(encoding="utf-8")
    records = [json.loads(line) for line in text.splitlines() if line.strip()]
    rows = sweep(records, thresholds())

    published = json.loads(
        (d / "gate_sweep_dev.json").read_text(encoding="utf-8"))
    if [r.as_dict() for r in rows] != published["sweep"]:
        print("el barrido recalculado no coincide con gate_sweep_dev.json",
              file=sys.stderr)
        return 1

    OUT.parent.mkdir(parents=True, exist_ok=True)
    plot(records, rows, chosen, OUT)
    print(f"escrito {OUT.relative_to(ROOT)} "
          f"(chunking {chunking}, umbral elegido {chosen:.2f})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
