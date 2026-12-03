"""
Lógica pura del eval de respuestas: sin Qdrant, sin Cohere, sin red.

Clasifica qué pasó con cada pregunta que pasó el gate, comparando la salida
cruda del modelo con la respuesta final de CanchaRAGSystem.answer_question.
"""

import unicodedata
from typing import Iterable, Optional

# Copias de los mensajes fijos de src/rag_system.py. Se duplican a propósito:
# este módulo no importa src/ para que los tests corran sin dependencias pesadas.
# tests/test_answer_metrics.py verifica que sigan coincidiendo.
NO_INFO_MESSAGE = (
    "Disculpá, esa información no la tengo disponible en este momento. "
    "¿Te puedo ayudar con algo más sobre la cancha?"
)
ERROR_MESSAGE = "Disculpá, hubo un error procesando tu consulta. Por favor, intentá de nuevo."
LANGUAGE_GUARD_MESSAGE = "Disculpá, hubo un error procesando tu consulta. ¿Podrías reformularla?"

# Frases con las que el modelo se abstiene por su cuenta (regla 3 y 6 del prompt).
_ABSTAIN_MARKERS = ("no la tengo disponible", "mi funcion es brindarte informacion sobre la cancha")

# Precios por millón de tokens de command-r-plus-08-2024, USD. Fuente: docs de
# Cohere y OpenRouter, consultados el 2026-12-02. Es una estimación: no sale de
# la factura.
PRICE_INPUT_PER_M = 2.50
PRICE_OUTPUT_PER_M = 10.00


def normalize(text: Optional[str]) -> str:
    """Minúsculas, sin tildes, espacios colapsados."""
    if not text:
        return ""
    t = unicodedata.normalize("NFKD", text.lower())
    t = "".join(c for c in t if not unicodedata.combining(c))
    return " ".join(t.split())


def contains_key(answer: str, variants: Iterable[str]) -> bool:
    """True si alguna variante del dato clave aparece en la respuesta (normalizadas)."""
    a = normalize(answer)
    return any(normalize(v) in a for v in variants if v)


def model_abstained(text: Optional[str]) -> bool:
    n = normalize(text)
    return any(m in n for m in _ABSTAIN_MARKERS)


def classify(raw: Optional[str], final: str) -> str:
    """
    Qué pasó en el pipeline, a partir de la salida cruda y la final:
      error           el pipeline devolvió ERROR_MESSAGE (excepción)
      gate_refused    no hubo llamada al modelo (no debería pasar acá)
      language_guard  el filtro de idioma reemplazó la respuesta
      hedging_guard   el filtro de frases de duda la reemplazó por NO_INFO_MESSAGE
      model_abstained el propio modelo contestó con el mensaje de abstención
      answered        la respuesta del modelo llegó tal cual al usuario
    """
    if final == ERROR_MESSAGE:
        return "error"
    if raw is None:
        return "gate_refused"
    if final == LANGUAGE_GUARD_MESSAGE and raw != final:
        return "language_guard"
    if final == NO_INFO_MESSAGE and raw.strip() != NO_INFO_MESSAGE:
        return "model_abstained" if model_abstained(raw) else "hedging_guard"
    if model_abstained(final):
        return "model_abstained"
    return "answered"


def score(group: str, outcome: str, final: str, variants: Iterable[str]) -> str:
    """
    Veredicto por pregunta:
      contestables:  correct | missing_key | wrongly_abstained | blocked_by_guard | error
      out_of_domain: correct_abstention | answered_needs_review | blocked_by_guard | error
    'answered_needs_review' en OOD: el modelo respondió algo; hay que leerlo a mano
    para saber si inventó o si dijo que no tiene el dato con otras palabras.
    """
    if outcome == "error":
        return "error"
    if outcome in ("language_guard", "hedging_guard"):
        return "blocked_by_guard"
    if group == "out_of_domain":
        return "correct_abstention" if outcome == "model_abstained" else "answered_needs_review"
    if outcome == "model_abstained":
        return "wrongly_abstained"
    return "correct" if contains_key(final, variants) else "missing_key"


ANSWERABLE_GROUPS = ("answerable", "answerable_hard")
# Veredictos con los que una pregunta fuera de dominio termina sin que el
# usuario reciba un dato: la frenó el gate, el modelo se abstuvo, o un guard
# reemplazó la salida por un mensaje fijo.
OOD_NO_ANSWER_VERDICTS = ("gate_refused", "correct_abstention", "blocked_by_guard")


def end_to_end(scored_rows: Iterable[dict]) -> dict:
    """
    Resultado de punta a punta (gate + modelo + guards) sobre TODAS las
    preguntas del split, no solo las que pasaron el gate.
    scored_rows: dicts con 'group' y 'verdict' (answers_scored_<split>.jsonl).
    """
    rows = list(scored_rows)
    out = {}
    for g in ANSWERABLE_GROUPS:
        rs = [r for r in rows if r["group"] == g]
        out[g] = {"total": len(rs), "correct": sum(r["verdict"] == "correct" for r in rs)}
    ans = [r for r in rows if r["group"] in ANSWERABLE_GROUPS]
    out["answerable_all"] = {"total": len(ans), "correct": sum(r["verdict"] == "correct" for r in ans)}
    ood = [r for r in rows if r["group"] == "out_of_domain"]
    out["out_of_domain"] = {
        "total": len(ood),
        "no_answer": sum(r["verdict"] in OOD_NO_ANSWER_VERDICTS for r in ood),
        "stopped_by_gate": sum(r["verdict"] == "gate_refused" for r in ood),
        "model_abstained": sum(r["verdict"] == "correct_abstention" for r in ood),
        "blocked_by_guard": sum(r["verdict"] == "blocked_by_guard" for r in ood),
        "answered_needs_review": sum(r["verdict"] == "answered_needs_review" for r in ood),
    }
    return out


def cost_usd(input_tokens: Optional[int], output_tokens: Optional[int]) -> Optional[float]:
    if input_tokens is None or output_tokens is None:
        return None
    return input_tokens / 1e6 * PRICE_INPUT_PER_M + output_tokens / 1e6 * PRICE_OUTPUT_PER_M
