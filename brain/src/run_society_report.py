"""A report in numbers comparing runs of the garden test scene, as in the Stanford
generative agents study: each seed played and measured the same way and, with
--comparar-reflexao, every seed also played without reflection, so the two conditions
can be compared.

    cd brain
    python -m src.run_society_report
    python -m src.run_society_report --seeds 1 2 3 4 5 6 7 8 9 10 --comparar-reflexao
    python -m src.run_society_report --saida ../logs/society/relatorio.md \
        --json ../logs/society/relatorio.json
    python -m src.run_society_report --mundo jardim --mundo jardim_b --comparar-reflexao

No language model, no GPU: the minds are rules, so ten runs take about a second. A saved
world (--mundo) is lived again from its journal in the database, which is only read; with
--comparar-reflexao it is also lived again without reflection, to see what reflection changed.
"""

import argparse
import json
import sys
from collections.abc import Callable, Sequence
from dataclasses import asdict
from pathlib import Path

import psycopg

from src.application.society.garden_scene import run_garden_scene
from src.application.society.journal import JournalError, SocietyJournal, relive
from src.application.society.social_loop import SocialLoop
from src.domain.society.run_report import Run, markdown, measure
from src.infrastructure.society_audit_trail import InMemoryAuditTrail
from src.infrastructure.society_sheets import read_sheets
from src.run_society_world import read_saved_worlds

WITH_REFLECTION = "com reflexao"
WITHOUT_REFLECTION = "sem reflexao"

Living = Callable[[str, InMemoryAuditTrail, bool], SocialLoop]
"""Lives one run (a seed or a saved world, by its label) into the trail, with or without
reflection."""


def play(seeds: Sequence[int], reflection_both_ways: bool, reflection: bool = True) -> list[Run]:
    """The garden test scene, once per seed."""
    sheets = read_sheets()
    by_label = {f"seed {seed}": seed for seed in seeds}

    def live(label: str, trail: InMemoryAuditTrail, reflects: bool) -> SocialLoop:
        return run_garden_scene(by_label[label], trail, sheets, reflects)

    return _measured(list(by_label), live, reflection_both_ways, reflection)


def lived_again(
    journal: SocietyJournal,
    world_ids: Sequence[str],
    reflection_both_ways: bool,
    reflection: bool = True,
) -> list[Run]:
    """Each saved world lived again from its whole journal; the journal is only read."""

    def live(world_id: str, trail: InMemoryAuditTrail, reflects: bool) -> SocialLoop:
        entries = journal.entries(world_id)
        if not entries:
            raise SystemExit(f"o mundo '{world_id}' nao tem diario")
        try:
            return relive(entries, trail, reflects)
        except JournalError as error:
            how = WITH_REFLECTION if reflects else WITHOUT_REFLECTION
            raise SystemExit(f"nao deu para refazer '{world_id}' {how}: {error}") from None

    return _measured(list(world_ids), live, reflection_both_ways, reflection)


def _measured(
    labels: list[str], live: Living, reflection_both_ways: bool, reflection: bool
) -> list[Run]:
    conditions = [True, False] if reflection_both_ways else [reflection]
    runs = []
    for reflects in conditions:
        condition = WITH_REFLECTION if reflects else WITHOUT_REFLECTION
        for label in labels:
            trail = InMemoryAuditTrail()
            loop = live(label, trail, reflects)
            shown = label if len(conditions) == 1 else f"{label} ({condition})"
            runs.append(measure(shown, condition, trail.entries, loop.society.profiles))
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
    parser.add_argument(
        "--mundo",
        action="append",
        default=[],
        help="mede o mundo guardado no banco com este nome, em vez das seeds (repete)",
    )
    parser.add_argument("--saida", type=Path, help="tambem grava o relatorio em Markdown")
    parser.add_argument("--json", type=Path, help="tambem grava os numeros de cada rodada em JSON")
    arguments = parser.parse_args()
    reflection = not arguments.sem_reflexao
    if not arguments.mundo:
        runs = play(arguments.seeds, arguments.comparar_reflexao, reflection)
    else:
        try:
            runs = lived_again(
                read_saved_worlds()[1], arguments.mundo, arguments.comparar_reflexao, reflection
            )
        except psycopg.Error as error:
            raise SystemExit(
                f"Sem o banco ({error.__class__.__name__}): nao li os mundos."
            ) from None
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
