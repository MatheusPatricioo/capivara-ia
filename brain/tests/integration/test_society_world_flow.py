"""From the world to the garden society and back: a real WebSocket server on a free port.
The world reports an event; the brain answers with each agent's judged action."""

import json
import time
from collections.abc import Callable, Iterator

import pytest
from websockets.sync.client import ClientConnection, connect

from src.application.society.garden_scene import build_loop, resume_loop, run_garden_scene
from src.application.society.world_session import SocietyWorldSession
from src.infrastructure.society_audit_trail import InMemoryAuditTrail
from src.infrastructure.society_event_message import WebSocketSocietyBody, society_state_message
from src.infrastructure.society_sheets import read_sheets
from src.infrastructure.world_server import WorldServer
from src.run_society_world import society_events_to

LOCAL_HOST = "127.0.0.1"
ANY_FREE_PORT = 0
WAIT_TIMEOUT_SECONDS = 2.0
DAWN = {
    "type": "society_event",
    "event_id": "w1",
    "kind": "day_started",
    "origin": "world",
    "place": "jardim",
    "day": 1,
    "minute": 360,
    "description": "amanheceu no jardim",
}


def wait_until(condition: Callable[[], bool]) -> None:
    deadline = time.monotonic() + WAIT_TIMEOUT_SECONDS
    while not condition() and time.monotonic() < deadline:
        time.sleep(0.01)
    assert condition(), "condition not met in time"


@pytest.fixture
def world() -> Iterator[ClientConnection]:
    servers: list[WorldServer] = []
    body = WebSocketSocietyBody(lambda message: servers[0].broadcast(message))
    session = SocietyWorldSession(build_loop(7, InMemoryAuditTrail(), read_sheets(), body=body))
    with WorldServer(LOCAL_HOST, ANY_FREE_PORT, on_event=society_events_to(session)) as server:
        servers.append(server)
        with connect(f"ws://{LOCAL_HOST}:{server.port}") as connection:
            wait_until(lambda: server.client_count == 1)
            yield connection


def test_each_agent_answers_the_dawn_with_a_judged_action(world: ClientConnection) -> None:
    world.send(json.dumps(DAWN))

    cast = sorted(sheet.agent_id for sheet in read_sheets())
    actions = [json.loads(world.recv(timeout=WAIT_TIMEOUT_SECONDS)) for _ in cast]

    assert sorted((a["type"], a["agent"], a["allowed"]) for a in actions) == [
        ("society_action", agent, True) for agent in cast
    ]


def test_a_world_that_connects_first_gets_the_resumed_clock_and_places() -> None:
    played = run_garden_scene(7, InMemoryAuditTrail(), read_sheets())
    resumed = resume_loop(played.snapshot(), InMemoryAuditTrail())
    with WorldServer(LOCAL_HOST, ANY_FREE_PORT, on_event=lambda _event: None) as server:
        server.broadcast(society_state_message(resumed.snapshot()), remember=True)
        with connect(f"ws://{LOCAL_HOST}:{server.port}") as connection:
            state = json.loads(connection.recv(timeout=WAIT_TIMEOUT_SECONDS))

    assert (state["type"], state["day"], state["positions"]) == (
        "society_state",
        2,
        played.society.state.positions,
    )
