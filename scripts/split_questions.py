"""
Valida evals/questions.jsonl y le asigna el split dev/test.

Validación:
- ids únicos y grupos conocidos.
- answerable y answerable_hard: `quote` debe aparecer textual en el documento
  y `key_variants` no puede estar vacío.
- out_of_domain: sin `quote` ni `key_variants`.

Split: estratificado por grupo, 60% dev / 40% test. Dentro de cada grupo los
ids se ordenan y se mezclan con una semilla fija, así el resultado no depende
del orden del archivo ni de splits anteriores. El umbral se elige solo con dev;
test se usa una vez.

Uso:
    python scripts/split_questions.py            # valida y reescribe el archivo
    python scripts/split_questions.py --check    # solo valida, falla si el split guardado no coincide
"""

import argparse
import json
import random
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
QUESTIONS = ROOT / "evals" / "questions.jsonl"
DOC = ROOT / "data" / "Info_cancha.txt"

GROUPS = ("answerable", "answerable_hard", "out_of_domain")
DEV_FRACTION = 0.6
SEED = 20261202


def load(path: Path) -> list:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def validate(rows: list, doc_text: str) -> list:
    errors = []
    ids = Counter(r["id"] for r in rows)
    errors += [f"id duplicado: {i}" for i, n in ids.items() if n > 1]
    for r in rows:
        rid, group = r["id"], r.get("group")
        if group not in GROUPS:
            errors.append(f"{rid}: grupo desconocido {group!r}")
            continue
        if group == "out_of_domain":
            if r.get("quote") or r.get("key_variants"):
                errors.append(f"{rid}: out_of_domain no lleva quote ni key_variants")
        else:
            if not r.get("quote"):
                errors.append(f"{rid}: falta quote")
            elif r["quote"] not in doc_text:
                errors.append(f"{rid}: la cita no aparece textual en el documento: {r['quote']!r}")
            if not r.get("key_variants"):
                errors.append(f"{rid}: falta key_variants")
    return errors


def assign_split(rows: list) -> dict:
    by_group = defaultdict(list)
    for r in rows:
        by_group[r["group"]].append(r["id"])
    split = {}
    rng = random.Random(SEED)
    for group in GROUPS:
        ids = sorted(by_group[group])
        rng.shuffle(ids)
        n_dev = round(len(ids) * DEV_FRACTION)
        for i, rid in enumerate(ids):
            split[rid] = "dev" if i < n_dev else "test"
    return split


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()

    rows = load(QUESTIONS)
    errors = validate(rows, DOC.read_text(encoding="utf-8"))
    if errors:
        print("\n".join(errors))
        return 1

    split = assign_split(rows)
    if args.check:
        bad = [r["id"] for r in rows if r.get("split") != split[r["id"]]]
        if bad:
            print(f"split desactualizado: {bad}")
            return 1
    else:
        for r in rows:
            r["split"] = split[r["id"]]
        QUESTIONS.write_text(
            "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8"
        )

    counts = Counter((r["group"], split[r["id"]]) for r in rows)
    for g in GROUPS:
        print(f"{g:16} dev={counts[(g, 'dev')]:2}  test={counts[(g, 'test')]:2}")
    print(f"{'total':16} dev={sum(v for (g, s), v in counts.items() if s == 'dev'):2}  "
          f"test={sum(v for (g, s), v in counts.items() if s == 'test'):2}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
