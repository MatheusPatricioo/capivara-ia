"""Replays a saved garden world from its journal, or forks it into a new world.

    python -m src.run_society_replay --mundo jardim                 # replay all, check it
    python -m src.run_society_replay --mundo jardim --ate 40        # the world after 40 events
    python -m src.run_society_replay --mundo jardim --ate 40 --bifurcar jardim_b

Replaying only reads: the original world's journal and state never change. A fork is a new
world that starts where the original was; a name already in use is refused. No model, no
GPU: the older brain's answers and the local model's come from the journal.
"""

import argparse
import sys
from pathlib import Path

from src.application.society.journal import JournalError, events_in, fork, replay
from src.application.society.rule_based_mind import RuleBasedPlanner, RuleBasedReflector
from src.application.society.snapshot import SocietySnapshot
from src.infrastructure.society_audit_trail import ConsoleAuditTrail, JsonlAuditTrail, TeeAuditTrail
from src.run_society_world import open_store


def main() -> None:
    parser = argparse.ArgumentParser(description="Repete ou bifurca um mundo da sociedade.")
    parser.add_argument("--mundo", required=True, help="nome do mundo guardado")
    parser.add_argument("--ate", type=int, default=None, help="quantos eventos repetir")
    parser.add_argument("--bifurcar", default=None, help="nome do mundo novo")
    parser.add_argument("--sem-reflexao", action="store_true", help="como o mundo foi rodado")
    parser.add_argument("--log", type=Path, default=None, help="arquivo JSONL do registro")
    arguments = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    opened = open_store()
    if opened is None:
        sys.exit("Sem PostgreSQL: nao ha diario para repetir.")
    store, journal = opened
    entries = journal.entries(arguments.mundo)
    if not entries:
        sys.exit(f"O mundo '{arguments.mundo}' nao tem diario.")
    trail = (
        ConsoleAuditTrail()
        if arguments.log is None
        else TeeAuditTrail(ConsoleAuditTrail(), JsonlAuditTrail(arguments.log))
    )
    reflector = None if arguments.sem_reflexao else RuleBasedReflector()
    try:
        if arguments.bifurcar is None:
            snapshot = replay(
                entries, RuleBasedPlanner(), trail, arguments.ate, reflector
            ).snapshot()
        else:
            snapshot = fork(
                arguments.mundo,
                arguments.bifurcar,
                arguments.ate,
                store,
                journal,
                RuleBasedPlanner(),
                trail,
                reflector,
            )
    except JournalError as error:
        sys.exit(f"Nao deu para repetir: {error}")
    upto = events_in(entries) if arguments.ate is None else arguments.ate
    print(f"Repeti '{arguments.mundo}' ate o evento {upto}: {snapshot.clock.label()}.")
    if arguments.bifurcar is not None:
        print(f"Mundo '{arguments.bifurcar}' criado ali; '{arguments.mundo}' nao mudou.")
    elif arguments.ate is None:
        print(_check(snapshot, store.load(arguments.mundo)))


def _check(replayed: SocietySnapshot, saved: SocietySnapshot | None) -> str:
    if saved is not None and same_state(replayed, saved):
        return "A repeticao chegou ao mesmo estado guardado."
    return "A repeticao NAO chegou ao estado guardado."


def same_state(one: SocietySnapshot, other: SocietySnapshot) -> bool:
    """Equal states, whatever order the store gave back memories of different agents in."""
    return (
        sorted(e.episode_id for e in one.episodes) == sorted(e.episode_id for e in other.episodes)
        and one.profiles == other.profiles
        and one.state == other.state
        and (one.clock, one.next_step, one.next_id) == (other.clock, other.next_step, other.next_id)
    )


if __name__ == "__main__":
    main()
