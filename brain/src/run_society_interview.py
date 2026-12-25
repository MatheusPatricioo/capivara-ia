"""Interviews the garden's animals after the test scene, as in the Stanford generative
agents study: each one answers from its own memories, beliefs, relations, feelings and plan,
and every answer names the memories and beliefs it rests on.

    cd brain
    python -m src.run_society_interview --seed 7
    python -m src.run_society_interview --seed 7 --bicho eva --bicho filhote
    python -m src.run_society_interview --seed 7 --pergunta "o que aconteceu na cerca?"
    python -m src.run_society_interview --seed 7 --json ../logs/society/entrevistas-7.json

No language model, no GPU: the answers are rules over each animal's state.
"""

import argparse
import json
import sys
from pathlib import Path

from src.application.society.garden_scene import run_garden_scene
from src.domain.society.interview import Interview, interview
from src.infrastructure.society_audit_trail import InMemoryAuditTrail
from src.infrastructure.society_sheets import read_sheets


def interviews(
    seed: int, agents: list[str], questions: tuple[str, ...], reflection: bool = True
) -> list[Interview]:
    """Plays the garden scene with this seed, then interviews the agents (all when empty)."""
    loop = run_garden_scene(seed, InMemoryAuditTrail(), read_sheets(), reflection)
    society = loop.society
    unknown = sorted(set(agents) - set(society.profiles))
    if unknown:
        raise SystemExit(
            f"bicho desconhecido: {', '.join(unknown)} (ha: {', '.join(sorted(society.profiles))})"
        )
    names = {agent_id: profile.core.name for agent_id, profile in society.profiles.items()}
    chosen = agents or sorted(society.profiles)
    return [
        interview(society.profiles[a], society.memories[a], names, loop.clock, questions)
        for a in chosen
    ]


def told(result: Interview) -> str:
    lines = [f"== {result.name} ({result.agent_id}), {result.at.label()}"]
    for answer in result.answers:
        proof = f"  [fontes: {', '.join(answer.sources)}]" if answer.sources else ""
        lines.append(f"P: {answer.question.text}\nR: {answer.text}{proof}")
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Entrevista os bichos do jardim depois da cena de teste."
    )
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument(
        "--bicho", action="append", default=[], help="id do bicho (repete; sem ele, todos)"
    )
    parser.add_argument("--pergunta", action="append", default=[], help="pergunta livre (repete)")
    parser.add_argument("--sem-reflexao", action="store_true", help="desliga a reflexao")
    parser.add_argument("--json", type=Path, help="tambem grava as entrevistas em JSON")
    arguments = parser.parse_args()
    results = interviews(
        arguments.seed, arguments.bicho, tuple(arguments.pergunta), not arguments.sem_reflexao
    )
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    print("\n\n".join(told(r) for r in results))
    if arguments.json:
        arguments.json.parent.mkdir(parents=True, exist_ok=True)
        records = [r.as_record() for r in results]
        arguments.json.write_text(
            json.dumps(records, ensure_ascii=False, indent=2), encoding="utf-8"
        )


if __name__ == "__main__":
    main()
