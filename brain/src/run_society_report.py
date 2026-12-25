"""A report in numbers comparing runs of the garden test scene, as in the Stanford
generative agents study: each seed played and measured the same way and, with
--comparar-reflexao, every seed also played without reflection, so the two conditions
can be compared.

    cd brain
    python -m src.run_society_report
    python -m src.run_society_report --seeds 1 2 3 4 5 6 7 8 9 10 --comparar-reflexao
    python -m src.run_society_report --saida ../logs/society/relatorio.md \
        --json ../logs/society/relatorio.json

No language model, no GPU: the minds are rules, so ten runs take about a second.
"""

import argparse
import json
import sys
from collections.abc import Sequence
from dataclasses import asdict
from pathlib import Path

from src.application.society.garden_scene import run_garden_scene
from src.domain.society.run_report import Run, markdown, measure
from src.infrastructure.society_audit_trail import InMemoryAuditTrail
from src.infrastructure.society_sheets import read_sheets

WITH_REFLECTION = "com reflexao"
WITHOUT_REFLECTION = "sem reflexao"


def play(seeds: Sequence[int], reflection_both_ways: bool, reflection: bool = True) -> list[Run]:
    conditions = [True, False] if reflection_both_ways else [reflection]
    sheets = read_sheets()
    runs = []
    for reflects in conditions:
        condition = WITH_REFLECTION if reflects else WITHOUT_REFLECTION
        for seed in seeds:
            trail = InMemoryAuditTrail()
            loop = run_garden_scene(seed, trail, sheets, reflects)
            label = f"seed {seed}" + ("" if len(conditions) == 1 else f" ({condition})")
            runs.append(measure(label, condition, trail.entries, loop.society.profiles))
    return runs


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Relatorio em numeros comparando rodadas do jardim."
    )
    parser.add_argument("--seeds", type=int, nargs="+", default=[1, 2, 3, 4, 5])
    parser.add_argument(
        "--comparar-reflexao", action="store_true", help="cada seed com e sem reflexao"
    )
    parser.add_argument("--sem-reflexao", action="store_true", help="todas as rodadas sem reflexao")
    parser.add_argument("--saida", type=Path, help="tambem grava o relatorio em Markdown")
    parser.add_argument("--json", type=Path, help="tambem grava os numeros de cada rodada em JSON")
    arguments = parser.parse_args()
    runs = play(arguments.seeds, arguments.comparar_reflexao, not arguments.sem_reflexao)
    report = markdown(runs)
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    print(report)
    numbers = json.dumps([asdict(run) for run in runs], ensure_ascii=False, indent=2)
    for path, text in ((arguments.saida, report), (arguments.json, numbers)):
        if path:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")


if __name__ == "__main__":
    main()
