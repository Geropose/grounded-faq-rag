"""
Captura dos corridas reales del sistema para el README
(docs/img/demo_runs.svg).

Indexa data/Info_cancha.txt con la configuración por defecto de
CanchaRAGSystem (la elegida con el eval) y hace dos preguntas:

  - una contestable, que pasa el gate y llega al modelo;
  - una fuera de dominio, que el gate rechaza sin llamar al modelo.

Lo que se muestra (score máximo, umbral, si se llamó al modelo y la respuesta
final) sale de la corrida, no está escrito a mano. La respuesta final es la que
devuelve CanchaRAGSystem.answer_question, sin cambios.

Requiere Qdrant en http://localhost:6333 y SECRET_KEY_COHERE en .env (una sola
llamada al modelo: la pregunta rechazada no gasta nada).

`rich` es solo para generar la imagen: se instala en el entorno local y no
está en requirements.txt.

Uso:
    python scripts/capture_demo_runs.py
"""

import logging
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from rich.console import Console  # noqa: E402
from rich.panel import Panel  # noqa: E402
from rich.table import Table  # noqa: E402

from src.rag_system import CanchaRAGSystem  # noqa: E402

DOC = ROOT / "data" / "Info_cancha.txt"
OUT = ROOT / "docs" / "img" / "demo_runs.svg"
COLLECTION = "demo_capture_cancha"

# Preguntas del eval (evals/questions.jsonl): a01 (answerable) y o09
# (out_of_domain: el documento no dice nada de señas).
QUESTIONS = [
    "¿Cuánto sale la cancha de fútbol 5?",
    "¿Cuánto hay que dejar de seña para reservar?",
]


class CallCounter:
    """Envuelve al chat model para saber si answer_question lo llamó."""

    def __init__(self, inner):
        self.inner = inner
        self.calls = 0

    def invoke(self, *args, **kwargs):
        self.calls += 1
        return self.inner.invoke(*args, **kwargs)


def run(rag: CanchaRAGSystem, counter: CallCounter, question: str) -> dict:
    _, max_score = rag._search_relevant_context(question)
    before = counter.calls
    answer = rag.answer_question(question)
    return {
        "question": question,
        "max_score": max_score,
        "threshold": rag.similarity_threshold,
        "llm_called": counter.calls > before,
        "answer": answer,
    }


def render(console: Console, r: dict, model_name: str) -> None:
    passed = r["max_score"] >= r["threshold"]
    op = "≥" if passed else "<"
    label = "[bold green]PASS[/]" if passed else "[bold red]REFUSED[/]"
    gate = f"{label}  {r['max_score']:.3f} {op} {r['threshold']:.2f}"
    if r["llm_called"]:
        llm = f"called ({model_name})"
    else:
        llm = "[bold]not called[/] (no tokens spent)"

    t = Table.grid(padding=(0, 2))
    t.add_column(style="dim", justify="right")
    t.add_column()
    t.add_row("question", f"[bold]{r['question']}[/]")
    t.add_row("max score", f"{r['max_score']:.3f}")
    t.add_row("gate", gate)
    t.add_row("LLM", llm)
    t.add_row("answer", r["answer"])
    border = "green" if passed else "red"
    if passed:
        title = "answered from the document"
    else:
        title = "refused by the similarity gate"
    console.print(Panel(t, title=title, title_align="left",
                        border_style=border, padding=(1, 2)))


def main() -> int:
    # Los logs van a stderr y no forman parte de la imagen.
    logging.disable(logging.CRITICAL)

    rag = CanchaRAGSystem(collection_name=COLLECTION)
    rag.load_and_index_document(str(DOC), recreate_collection=True)
    model_name = rag.model.model
    counter = CallCounter(rag.model)
    rag.model = counter

    results = [run(rag, counter, q) for q in QUESTIONS]

    console = Console(record=True, width=96)
    console.print(f"[dim]grounded-faq-rag · chunking={rag.chunking} · "
                  f"threshold={rag.similarity_threshold:.2f} · "
                  f"document={DOC.name}[/]")
    console.print()
    for r in results:
        render(console, r, model_name)

    OUT.parent.mkdir(parents=True, exist_ok=True)
    console.save_svg(str(OUT),
                     title="grounded-faq-rag: one answer, one refusal")
    print(f"escrito {OUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
