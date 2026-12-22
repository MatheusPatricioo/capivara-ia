"""Runs the garden test scene and prints its audit log, one readable line per step.

    cd brain
    python -m src.run_garden_scene --seed 7
    python -m src.run_garden_scene --seed 7 --sem-reflexao
    python -m src.run_garden_scene --seed 7 --log ../logs/society/cena-7.jsonl

No language model, no GPU: the minds are simple rules, so it runs in a blink.
"""

import argparse
import sys
from pathlib import Path

from src.application.society.garden_scene import run_garden_scene
from src.infrastructure.society_audit_trail import (
    InMemoryAuditTrail,
    JsonlAuditTrail,
    TeeAuditTrail,
)
from src.infrastructure.society_sheets import read_sheets


def main() -> None:
    parser = argparse.ArgumentParser(description="Cena de teste do jardim (multiagente).")
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument("--sem-reflexao", action="store_true", help="desliga a reflexao")
    parser.add_argument("--log", type=Path, help="tambem grava o log de auditoria em JSONL")
    arguments = parser.parse_args()
    memory = InMemoryAuditTrail()
    trail = TeeAuditTrail(memory, JsonlAuditTrail(arguments.log)) if arguments.log else memory
    run_garden_scene(arguments.seed, trail, read_sheets(), reflection=not arguments.sem_reflexao)
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    for entry in memory.entries:
        print(entry.narrated())


if __name__ == "__main__":
    main()
