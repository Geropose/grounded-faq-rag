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


def cost_usd(input_tokens: Optional[int], output_tokens: Optional[int]) -> Optional[float]:
    if input_tokens is None or output_tokens is None:
        return None
    return input_tokens / 1e6 * PRICE_INPUT_PER_M + output_tokens / 1e6 * PRICE_OUTPUT_PER_M
