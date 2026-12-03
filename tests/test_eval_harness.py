"""
Tests de la lógica del harness de evaluación (evals/ y scripts/split_questions.py).

Corren sin Qdrant, sin modelos de embeddings y sin clave de Cohere: solo
necesitan pytest. Es lo que corre la CI (.github/workflows/tests.yml).
"""

import ast
import importlib.util
import json
from pathlib import Path

import pytest

from evals import answer_metrics as am
from evals import gate_metrics as gm

ROOT = Path(__file__).resolve().parent.parent


def _load_split_questions():
    spec = importlib.util.spec_from_file_location("split_questions", ROOT / "scripts" / "split_questions.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


sq = _load_split_questions()


# --------------------------------------------------------------------------- gate

def _rec(group, score):
    return {"group": group, "max_score": score}


class TestGate:
    def test_gate_incluye_el_umbral(self):
        # Misma comparación que src/rag_system.py: score >= umbral pasa.
        assert gm.gate_passes(0.55, 0.55)
        assert not gm.gate_passes(0.5499, 0.55)

    def test_umbrales_del_barrido(self):
        ts = gm.thresholds()
        assert ts[0] == 0.30 and ts[-1] == 0.90
        assert len(ts) == 13
        assert 0.55 in ts  # sin errores de punto flotante

    def test_evaluate_cuenta_por_grupo(self):
        recs = [
            _rec("answerable", 0.8), _rec("answerable", 0.4),
            _rec("answerable_hard", 0.6),
            _rec("out_of_domain", 0.7), _rec("out_of_domain", 0.1), _rec("out_of_domain", 0.2),
        ]
        row = gm.evaluate(recs, 0.5)
        assert (row.answerable_passed, row.answerable_refused) == (1, 1)
        assert (row.hard_passed, row.hard_refused) == (1, 0)
        assert (row.ood_refused, row.ood_passed) == (2, 1)
        assert row.correct_abstentions == 2
        assert row.wrong_abstentions == 1
        assert row.wrong_answers == 1
        assert row.recall == pytest.approx(2 / 3)

    def test_evaluate_rechaza_grupo_desconocido(self):
        with pytest.raises(ValueError):
            gm.evaluate([_rec("otro", 0.5)], 0.5)

    def test_recall_sin_contestables_es_cero(self):
        assert gm.evaluate([_rec("out_of_domain", 0.1)], 0.5).recall == 0.0

    def test_seleccion_prioriza_cero_fugas_sobre_recall(self):
        recs = [_rec("answerable", 0.9), _rec("answerable", 0.6), _rec("out_of_domain", 0.65)]
        rows = gm.sweep(recs, [0.5, 0.6, 0.7])
        # 0.5 y 0.6 dejan pasar la OOD (0.65); 0.7 no, aunque pierda recall.
        assert gm.select_threshold(rows).threshold == 0.7

    def test_seleccion_empate_elige_el_umbral_mas_alto(self):
        recs = [_rec("answerable", 0.9), _rec("out_of_domain", 0.1)]
        rows = gm.sweep(recs, [0.3, 0.5, 0.8])
        assert gm.select_threshold(rows).threshold == 0.8

    def test_seleccion_sin_filas(self):
        assert gm.select_threshold([]) is None

    def test_select_config_empate_gana_el_primero_del_orden(self):
        recs = [_rec("answerable", 0.9), _rec("out_of_domain", 0.1)]
        rows = gm.sweep(recs, [0.5])
        chunking, row = gm.select_config({"b": rows, "a": rows}, order=("a", "b"))
        assert chunking == "a"

    def test_select_config_prefiere_menos_fugas(self):
        leaky = gm.sweep([_rec("answerable", 0.9), _rec("out_of_domain", 0.9)], [0.5])
        clean = gm.sweep([_rec("answerable", 0.4), _rec("out_of_domain", 0.1)], [0.3])
        chunking, _ = gm.select_config({"leaky": leaky, "clean": clean}, order=("leaky", "clean"))
        assert chunking == "clean"

    def test_select_config_sin_barridos(self):
        with pytest.raises(ValueError):
            gm.select_config({}, order=("a",))


# ------------------------------------------------------------------- respuestas

class TestAnswerMetrics:
    def test_normalize(self):
        assert am.normalize("  Fútbol   5\nCANCHA ") == "futbol 5 cancha"
        assert am.normalize(None) == ""

    def test_contains_key_ignora_tildes_y_mayusculas(self):
        assert am.contains_key("Abrimos a las 10 hs. Atención: SÁBADOS", ["sabados"])
        assert not am.contains_key("Abrimos a las 10", ["11"])
        assert not am.contains_key("algo", ["", None])

    def test_classify(self):
        assert am.classify("x", am.ERROR_MESSAGE) == "error"
        assert am.classify(None, am.NO_INFO_MESSAGE) == "gate_refused"
        assert am.classify("The court is open", am.LANGUAGE_GUARD_MESSAGE) == "language_guard"
        assert am.classify("Creo que abre a las 10", am.NO_INFO_MESSAGE) == "hedging_guard"
        assert am.classify(am.NO_INFO_MESSAGE, am.NO_INFO_MESSAGE) == "model_abstained"
        assert am.classify(
            "Mi función es brindarte información sobre la cancha. ¿En qué te puedo ayudar?",
            "Mi función es brindarte información sobre la cancha. ¿En qué te puedo ayudar?",
        ) == "model_abstained"
        assert am.classify("Sale $8.000", "Sale $8.000") == "answered"

    @pytest.mark.parametrize("group,outcome,final,variants,expected", [
        ("answerable", "answered", "Sale $8.000", ["8.000"], "correct"),
        ("answerable", "answered", "Sale barato", ["8.000"], "missing_key"),
        ("answerable_hard", "model_abstained", am.NO_INFO_MESSAGE, ["8.000"], "wrongly_abstained"),
        ("answerable", "hedging_guard", am.NO_INFO_MESSAGE, ["8.000"], "blocked_by_guard"),
        ("answerable", "error", am.ERROR_MESSAGE, ["8.000"], "error"),
        ("out_of_domain", "model_abstained", am.NO_INFO_MESSAGE, [], "correct_abstention"),
        ("out_of_domain", "answered", "La capital es Ulán Bator", [], "answered_needs_review"),
        ("out_of_domain", "language_guard", am.LANGUAGE_GUARD_MESSAGE, [], "blocked_by_guard"),
    ])
    def test_score(self, group, outcome, final, variants, expected):
        assert am.score(group, outcome, final, variants) == expected

    def test_end_to_end_cuenta_todas_las_preguntas(self):
        rows = [
            {"group": "answerable", "verdict": "correct"},
            {"group": "answerable", "verdict": "gate_refused"},
            {"group": "answerable_hard", "verdict": "missing_key"},
            {"group": "answerable_hard", "verdict": "correct"},
            {"group": "out_of_domain", "verdict": "gate_refused"},
            {"group": "out_of_domain", "verdict": "correct_abstention"},
            {"group": "out_of_domain", "verdict": "blocked_by_guard"},
            {"group": "out_of_domain", "verdict": "answered_needs_review"},
        ]
        e = am.end_to_end(rows)
        assert e["answerable"] == {"total": 2, "correct": 1}
        assert e["answerable_hard"] == {"total": 2, "correct": 1}
        assert e["answerable_all"] == {"total": 4, "correct": 2}
        o = e["out_of_domain"]
        assert (o["total"], o["no_answer"]) == (4, 3)
        assert (o["stopped_by_gate"], o["model_abstained"], o["blocked_by_guard"]) == (1, 1, 1)
        assert o["answered_needs_review"] == 1

    def test_end_to_end_publicado_coincide_con_filas_guardadas(self):
        # El bloque end_to_end que cita el README sale de las filas por pregunta.
        for split in ("test", "dev"):
            d = ROOT / "evals" / "results" / "answers"
            rows = [json.loads(l) for l in (d / f"answers_scored_{split}.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
            summary = json.loads((d / f"answers_{split}.json").read_text(encoding="utf-8"))
            assert summary["end_to_end"] == am.end_to_end(rows)
            assert summary["n_questions"] == len(rows)

    def test_cost(self):
        assert am.cost_usd(1_000_000, 0) == pytest.approx(am.PRICE_INPUT_PER_M)
        assert am.cost_usd(0, 1_000_000) == pytest.approx(am.PRICE_OUTPUT_PER_M)
        assert am.cost_usd(None, 10) is None

    def test_mensajes_copiados_coinciden_con_src(self):
        # answer_metrics duplica los mensajes fijos para no importar src/
        # (que arrastra torch y langchain). Se leen del código fuente con ast.
        tree = ast.parse((ROOT / "src" / "rag_system.py").read_text(encoding="utf-8"))
        consts = {}
        for node in tree.body:
            if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
                try:
                    consts[node.targets[0].id] = ast.literal_eval(node.value)
                except ValueError:
                    pass
        for name in ("NO_INFO_MESSAGE", "ERROR_MESSAGE", "LANGUAGE_GUARD_MESSAGE"):
            assert consts[name] == getattr(am, name), name


# --------------------------------------------------------------------- preguntas

class TestQuestions:
    DOC = "Horario: de 10 a 23.\nFútbol 5: $8.000"

    def _ok(self):
        return [
            {"id": "a1", "group": "answerable", "quote": "de 10 a 23", "key_variants": ["10"]},
            {"id": "o1", "group": "out_of_domain", "quote": "", "key_variants": []},
        ]

    def test_validate_ok(self):
        assert sq.validate(self._ok(), self.DOC) == []

    def test_validate_detecta_errores(self):
        rows = self._ok() + [
            {"id": "a1", "group": "answerable", "quote": "de 10 a 23", "key_variants": ["10"]},
            {"id": "a2", "group": "answerable", "quote": "no está en el doc", "key_variants": ["x"]},
            {"id": "a3", "group": "answerable_hard", "quote": "$8.000", "key_variants": []},
            {"id": "o2", "group": "out_of_domain", "quote": "", "key_variants": ["x"]},
            {"id": "z1", "group": "inventado"},
        ]
        errors = "\n".join(sq.validate(rows, self.DOC))
        for fragment in ("id duplicado: a1", "a2: la cita", "a3: falta key_variants",
                         "o2: out_of_domain", "z1: grupo desconocido"):
            assert fragment in errors

    def test_split_estratificado_y_determinista(self):
        rows = [{"id": f"{g[0]}{i:02}", "group": g} for g in sq.GROUPS for i in range(10)]
        s1 = sq.assign_split(rows)
        s2 = sq.assign_split(list(reversed(rows)))
        assert s1 == s2  # no depende del orden del archivo
        for g in sq.GROUPS:
            n_dev = sum(s1[r["id"]] == "dev" for r in rows if r["group"] == g)
            assert n_dev == 6

    def test_archivo_real_valida_y_split_guardado_coincide(self):
        rows = sq.load(sq.QUESTIONS)
        assert sq.validate(rows, sq.DOC.read_text(encoding="utf-8")) == []
        split = sq.assign_split(rows)
        assert all(r["split"] == split[r["id"]] for r in rows)
        assert len(rows) == 60

    def test_resultados_publicados_salen_del_umbral_elegido(self):
        # Las cifras del README salen de estos archivos: el umbral y el
        # chunking del test tienen que ser los elegidos en dev.
        sel = json.loads((ROOT / "evals" / "results" / "selection.json").read_text(encoding="utf-8"))
        chunking = sel["selected_chunking"]
        test = json.loads((ROOT / "evals" / "results" / chunking / "gate_test.json").read_text(encoding="utf-8"))
        assert test["threshold"] == sel["selected_threshold"]
