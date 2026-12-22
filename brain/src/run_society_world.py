"""Runs the garden society for a live world: the Godot world reports events over the
WebSocket (society_event) and gets back each agent's action, allowed or blocked by the
rules (society_action). Every step is printed and written to a JSONL audit log.

    cd brain
    python -m src.run_society_world --seed 7
    # then open the world with CAPYBARA_BRAIN_URL=ws://127.0.0.1:8766

No language model, no GPU: the minds are simple rules. Stop with Ctrl+C.
"""

import argparse
import sys
import threading
from collections.abc import Callable
from pathlib import Path

from src.application.society.garden_scene import build_loop
from src.application.society.world_session import SocietyWorldSession
from src.infrastructure.society_audit_trail import (
    ConsoleAuditTrail,
    JsonlAuditTrail,
    TeeAuditTrail,
)
from src.infrastructure.society_event_message import SocietyEventMessage, WebSocketSocietyBody
from src.infrastructure.world_messages import WorldEvent
from src.infrastructure.world_server import WorldServer

DEFAULT_LOG = Path("..") / "logs" / "society" / "mundo.jsonl"
SOCIETY_PORT = 8766
"""Not the capybara brain's 8765: the world points at it with CAPYBARA_BRAIN_URL, which
also keeps the world from starting the full brain (and its model) on its own."""


def main() -> None:
    parser = argparse.ArgumentParser(description="Sociedade do jardim ligada ao mundo.")
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument("--sem-reflexao", action="store_true", help="desliga a reflexao")
    parser.add_argument("--log", type=Path, default=DEFAULT_LOG)
    parser.add_argument("--port", type=int, default=SOCIETY_PORT)
    arguments = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    trail = TeeAuditTrail(ConsoleAuditTrail(), JsonlAuditTrail(arguments.log))
    # The body talks through the server, and the server hands events to the session that
    # owns the body: the lambda looks the server up only when the first action is sent.
    body = WebSocketSocietyBody(lambda message: server.broadcast(message))
    session = SocietyWorldSession(
        build_loop(arguments.seed, trail, not arguments.sem_reflexao, body)
    )
    server = WorldServer("127.0.0.1", arguments.port, on_event=society_events_to(session))
    with server:
        print(f"Sociedade do jardim esperando o mundo em ws://127.0.0.1:{server.port}")
        threading.Event().wait()


def society_events_to(session: SocietyWorldSession) -> Callable[[WorldEvent], None]:
    """Only garden events go to the society; anything else from the world is ignored."""

    def receive(event: WorldEvent) -> None:
        if isinstance(event, SocietyEventMessage):
            session.receive(event.to_event())

    return receive


if __name__ == "__main__":
    main()
