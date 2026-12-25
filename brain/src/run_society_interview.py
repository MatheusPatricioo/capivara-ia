"""Interviews the garden's animals after the test scene or in a saved world, as in the
Stanford generative agents study: each one answers from its own memories, beliefs,
relations, feelings and plan, and every answer names the memories and beliefs it rests on.

    cd brain
    python -m src.run_society_interview --seed 7
    python -m src.run_society_interview --seed 7 --bicho eva --bicho filhote
    python -m src.run_society_interview --seed 7 --pergunta "o que aconteceu na cerca?"
    python -m src.run_society_interview --seed 7 --json ../logs/society/entrevistas-7.json
    python -m src.run_society_interview --mundo jardim   # the world the Godot garden saved

No language model, no GPU: the answers are rules over each animal's state. A saved world
is only read from the database, never changed.
"""

import argparse
import json
import sys
from pathlib import Path

import psycopg

from src.application.society.garden_scene import resume_loop, run_garden_scene
from src.application.society.ports import SocietyStore
from src.application.society.social_loop import SocialLoop
from src.domain.society.interview import Interview, interview
from src.infrastructure.society_audit_trail import InMemoryAuditTrail
from src.infrastructure.society_sheets import read_sheets
from src.run_society_world import read_saved_worlds


def scene(seed: int, reflection: bool = True) -> SocialLoop:
    """The garden test scene played with this seed."""
    return run_garden_scene(seed, InMemoryAuditTrail(), read_sheets(), reflection)


def saved_world(store: SocietyStore, world_id: str) -> SocialLoop:
    """The world as it was last saved, at its own hour; the store is only read."""
    saved = store.load(world_id)
    if saved is None:
        raise SystemExit(f"nao ha mundo guardado com o nome '{world_id}'")
    return resume_loop(saved, InMemoryAuditTrail())


def interviews(loop: SocialLoop, agents: list[str], questions: tuple[str, ...]) -> list[Interview]:
    """Interviews the agents of this world (all when empty) at its current hour."""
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
    parser.add_argument(
        "--mundo", help="entrevista o mundo guardado no banco com este nome, em vez da cena"
    )
    parser.add_argument("--json", type=Path, help="tambem grava as entrevistas em JSON")
    arguments = parser.parse_args()
    if arguments.mundo is None:
        loop = scene(arguments.seed, not arguments.sem_reflexao)
    else:
        try:
            loop = saved_world(read_saved_worlds()[0], arguments.mundo)
        except psycopg.Error as error:
            raise SystemExit(f"Sem o banco ({error.__class__.__name__}): nao li o mundo.") from None
    results = interviews(loop, arguments.bicho, tuple(arguments.pergunta))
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
