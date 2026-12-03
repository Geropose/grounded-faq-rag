"""
Lógica pura del eval del gate: sin Qdrant, sin modelos, sin red.

El gate de CanchaRAGSystem deja pasar una pregunta al LLM si al menos un
fragmento recuperado tiene score >= umbral; si no, devuelve NO_INFO_MESSAGE.
Eso equivale a `max_score >= umbral`, así que alcanza con guardar el score
máximo de cada pregunta una vez y barrer umbrales sobre ese número.
"""

from dataclasses import dataclass, asdict
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

GROUPS = ("answerable", "answerable_hard", "out_of_domain")
ANSWERABLE_GROUPS = ("answerable", "answerable_hard")


def gate_passes(max_score: float, threshold: float) -> bool:
    """Misma comparación que src/rag_system.py: pasa si score >= umbral."""
    return max_score >= threshold


def thresholds(start: float = 0.30, stop: float = 0.90, step: float = 0.05) -> List[float]:
    """Umbrales del barrido, redondeados para evitar 0.30000000000000004."""
    n = int(round((stop - start) / step))
    return [round(start + i * step, 2) for i in range(n + 1)]


@dataclass
class SweepRow:
    threshold: float
    # answerable: el gate dejó pasar (bien) / rechazó (abstención incorrecta)
    answerable_total: int
    answerable_passed: int
    hard_total: int
    hard_passed: int
    # out_of_domain: rechazó (abstención correcta) / dejó pasar (respuesta incorrecta)
    ood_total: int
    ood_refused: int

    @property
    def answerable_refused(self) -> int:
        return self.answerable_total - self.answerable_passed

    @property
    def hard_refused(self) -> int:
        return self.hard_total - self.hard_passed

    @property
    def ood_passed(self) -> int:
        return self.ood_total - self.ood_refused

    @property
    def correct_abstentions(self) -> int:
        return self.ood_refused

    @property
    def wrong_abstentions(self) -> int:
        return self.answerable_refused + self.hard_refused

    @property
    def wrong_answers(self) -> int:
        """Preguntas fuera de dominio que el gate dejó llegar al LLM."""
        return self.ood_passed

    @property
    def recall(self) -> float:
        """Fracción de preguntas contestables (ambos grupos) que pasan el gate."""
        total = self.answerable_total + self.hard_total
        return (self.answerable_passed + self.hard_passed) / total if total else 0.0

    def as_dict(self) -> dict:
        d = asdict(self)
        d.update(
            answerable_refused=self.answerable_refused,
            hard_refused=self.hard_refused,
            ood_passed=self.ood_passed,
            correct_abstentions=self.correct_abstentions,
            wrong_abstentions=self.wrong_abstentions,
            wrong_answers=self.wrong_answers,
            recall=round(self.recall, 4),
        )
        return d


def evaluate(records: Iterable[dict], threshold: float) -> SweepRow:
    """records: dicts con 'group' y 'max_score'."""
    counts = {g: [0, 0] for g in GROUPS}  # [total, passed]
    for r in records:
        if r["group"] not in counts:
            raise ValueError(f"grupo desconocido: {r['group']!r}")
        c = counts[r["group"]]
        c[0] += 1
        c[1] += gate_passes(r["max_score"], threshold)
    return SweepRow(
        threshold=threshold,
        answerable_total=counts["answerable"][0],
        answerable_passed=counts["answerable"][1],
        hard_total=counts["answerable_hard"][0],
        hard_passed=counts["answerable_hard"][1],
        ood_total=counts["out_of_domain"][0],
        ood_refused=counts["out_of_domain"][0] - counts["out_of_domain"][1],
    )


def sweep(records: Sequence[dict], ts: Sequence[float]) -> List[SweepRow]:
    return [evaluate(records, t) for t in ts]


SELECTION_CRITERION = (
    "1) Entre los umbrales barridos, quedarse con los que dejan pasar el menor número de "
    "preguntas fuera de dominio en dev (idealmente cero). "
    "2) Entre esos, el de mayor recall sobre las contestables (answerable + answerable_hard). "
    "3) Si sigue habiendo empate, el umbral más alto: ante la duda, el sistema prefiere abstenerse."
)


def select_threshold(rows: Sequence[SweepRow]) -> Optional[SweepRow]:
    """Aplica SELECTION_CRITERION. Devuelve None si no hay filas."""
    if not rows:
        return None
    min_leaks = min(r.wrong_answers for r in rows)
    safest = [r for r in rows if r.wrong_answers == min_leaks]
    best_recall = max(r.recall for r in safest)
    tied = [r for r in safest if r.recall == best_recall]
    return max(tied, key=lambda r: r.threshold)


CONFIG_TIEBREAK = (
    "Entre estrategias de chunking se aplica el mismo criterio sobre todos los pares "
    "(chunking, umbral); si dos estrategias empatan, gana la que figura primero en la lista "
    "de candidatas, que está ordenada de la más parecida al sistema original a la más distinta."
)


def select_config(rows_by_config: Dict[str, Sequence[SweepRow]], order: Sequence[str]) -> Tuple[str, SweepRow]:
    """Aplica SELECTION_CRITERION + CONFIG_TIEBREAK. Devuelve (chunking, fila elegida)."""
    best = {c: select_threshold(rows_by_config[c]) for c in order if rows_by_config.get(c)}
    if not best:
        raise ValueError("no hay barridos para elegir")
    min_leaks = min(r.wrong_answers for r in best.values())
    safest = {c: r for c, r in best.items() if r.wrong_answers == min_leaks}
    best_recall = max(r.recall for r in safest.values())
    for c in order:
        if c in safest and safest[c].recall == best_recall:
            return c, safest[c]
    raise AssertionError("inalcanzable")
