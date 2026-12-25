"""Runs the garden society for a live world: the Godot world reports events over the
WebSocket (society_event) and gets back each agent's action, allowed or blocked by the
rules (society_action). Every step is printed and written to a JSONL audit log.

    cd brain
    python -m src.run_society_world --seed 7
    python -m src.run_society_world --modelo qwen3:8b   # a local model chooses and reflects
    # then open the world: it reaches ws://127.0.0.1:8798 on its own (CAPYBARA_SOCIETY_URL
    # points it elsewhere)

The minds are simple rules; --modelo adds a local Ollama model behind them. The mother's
recall uses Ollama's embedder when the older brain's memory holds discoveries. Stop with
Ctrl+C.
"""

import argparse
import sys
import threading
from collections.abc import Callable
from contextlib import ExitStack
from pathlib import Path
from typing import Final

import httpx
import psycopg

from src.application.society.founding_agents import remembering_old_feelings
from src.application.society.garden_scene import build_loop, resume_loop
from src.application.society.journal import (
    Checkpoint,
    Happened,
    JournalEntry,
    JournalingModel,
    JournalingPastLife,
    SocietyJournal,
)
from src.application.society.ports import PastLife, SocietyStore
from src.application.society.snapshot import SocietySnapshot
from src.application.society.social_loop import SocialLoop
from src.application.society.world_session import SocietyWorldSession, StateListener
from src.capybara_heart import FEELINGS_FILE_NAME
from src.domain.language_model import LanguageModelError, StructuredLanguageModel
from src.domain.society.sheet import AgentSheet
from src.domain.society.sim_time import SimTime
from src.domain.society.world_event import WorldEvent as SocietyEvent
from src.infrastructure.memory_database import CONNECT_TIMEOUT_SECONDS
from src.infrastructure.ollama_language_model import (
    OllamaGenerationOptions,
    OllamaLanguageModel,
)
from src.infrastructure.ollama_text_embedder import OllamaTextEmbedder
from src.infrastructure.postgres_discovery_memory import create_memory_pool
from src.infrastructure.society_audit_trail import (
    ConsoleAuditTrail,
    JsonlAuditTrail,
    TeeAuditTrail,
)
from src.infrastructure.society_database import (
    apply_society_schema,
    society_database_settings,
    society_discoveries_dir,
)
from src.infrastructure.society_event_message import (
    SocietyEventMessage,
    WebSocketSocietyBody,
    WebSocketSocietyThoughts,
    society_state_message,
)
from src.infrastructure.society_journal_store import PostgresSocietyJournal
from src.infrastructure.society_past_life import OldBrainPastLife, RagPastLife, old_feelings
from src.infrastructure.society_sheets import read_sheets
from src.infrastructure.society_store import PostgresSocietyStore
from src.infrastructure.world_messages import WorldEvent
from src.infrastructure.world_server import WorldServer
from src.long_term_memory import build_discovery_memory

DEFAULT_LOG = Path("..") / "logs" / "society" / "mundo.jsonl"
DEFAULT_WORLD = "jardim"
COUNT_DISCOVERIES: Final = "SELECT count(*) FROM discoveries"
MODEL_KEEP_ALIVE: Final = "30m"
"""Ollama keeps the model on the GPU this long after the last answer, then frees it."""
MODEL_OPTIONS: Final = OllamaGenerationOptions(num_predict=96, temperature=0.0, repeat_penalty=1.1)
"""A choice or one short sentence: a short answer keeps the world from waiting on it."""
SOCIETY_PORT = 8798
"""Not the capybara brain's port (8765, or 8799 since that brain moved off a port other
programs hold; 8766 is held by one too). The world reaches it on a line of its own
(SocietyLink, or CAPYBARA_SOCIETY_URL), and the garden scene keeps the full brain (and its
model) from starting."""


def main() -> None:
    parser = argparse.ArgumentParser(description="Sociedade do jardim ligada ao mundo.")
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument("--sem-reflexao", action="store_true", help="desliga a reflexao")
    parser.add_argument("--log", type=Path, default=DEFAULT_LOG)
    parser.add_argument("--port", type=int, default=SOCIETY_PORT)
    parser.add_argument("--mundo", default=DEFAULT_WORLD, help="nome do mundo guardado")
    parser.add_argument(
        "--sem-persistencia", action="store_true", help="comeca do zero e nao guarda nada"
    )
    parser.add_argument(
        "--descobertas",
        type=Path,
        default=None,
        help="pasta do cerebro antigo (padrao: DISCOVERIES_DIR do .env), so leitura",
    )
    parser.add_argument(
        "--modelo",
        default=None,
        help="modelo local do Ollama que escolhe reacoes e escreve reflexoes (ex.: qwen3:8b)",
    )
    arguments = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    with ExitStack() as stack:
        past_life = open_past_life(arguments.descobertas or society_discoveries_dir(), stack)
        model = None if arguments.modelo is None else open_model(arguments.modelo, stack)
        live(arguments, past_life, model)


def live(
    arguments: argparse.Namespace,
    past_life: PastLife,
    model: StructuredLanguageModel | None = None,
) -> None:
    # The body, the thought panel and the state talk through the server, and the server
    # hands events to the session that owns them: the lambdas look the server up when used.
    thoughts = WebSocketSocietyThoughts(lambda message: server.broadcast(message))
    trail = TeeAuditTrail(ConsoleAuditTrail(), JsonlAuditTrail(arguments.log), thoughts)
    body = WebSocketSocietyBody(lambda message: server.broadcast(message))
    reflection = not arguments.sem_reflexao
    opened = None if arguments.sem_persistencia else open_store()
    store = None if opened is None else opened[0]
    saved = None if store is None else store.load(arguments.mundo)
    writer = (
        None if opened is None else JournalWriter(opened[1], arguments.mundo, model is not None)
    )
    if writer is not None:
        past_life = JournalingPastLife(past_life, writer.write)
        model = None if model is None else JournalingModel(model, writer.write)
    discoveries = arguments.descobertas or society_discoveries_dir()
    loop = (
        build_loop(arguments.seed, trail, _sheets(discoveries), reflection, body, past_life, model)
        if saved is None
        else resume_loop(saved, trail, reflection, body, read_sheets(), past_life, model)
    )
    listeners: list[StateListener] = [
        lambda snapshot: server.broadcast(society_state_message(snapshot), remember=True)
    ]
    if store is not None:
        listeners.append(saving_to(store, arguments.mundo))
    if writer is not None:
        writer.start(loop)
    events = [] if writer is None else [writer.heard]
    session = SocietyWorldSession(loop, listeners, events)
    server = WorldServer("127.0.0.1", arguments.port, on_event=society_events_to(session))
    with server:
        server.broadcast(society_state_message(loop.snapshot()), remember=True)
        print(_start_line(saved is not None, loop.clock, arguments.mundo))
        print(f"Sociedade do jardim esperando o mundo em ws://127.0.0.1:{server.port}")
        threading.Event().wait()


def _sheets(discoveries_dir: Path) -> list[AgentSheet]:
    """The sheets, with how the mother last felt in the older brain when it left a trace."""
    feelings = old_feelings(discoveries_dir / FEELINGS_FILE_NAME)
    sheets = read_sheets()
    return sheets if feelings is None else remembering_old_feelings(sheets, feelings)


def open_model(name: str, stack: ExitStack) -> StructuredLanguageModel | None:
    """The local model, already loaded on the GPU, or None (the rules alone) when Ollama
    cannot load it."""
    settings = society_database_settings()
    http = stack.enter_context(
        httpx.Client(base_url=settings.ollama_base_url, timeout=settings.ollama_timeout_seconds)
    )
    model = OllamaLanguageModel(http, name, MODEL_OPTIONS, keep_alive=MODEL_KEEP_ALIVE, think=False)
    try:
        model.warm_up()
    except LanguageModelError as error:
        print(f"Sem o modelo local {name} ({error}): a sociedade pensa so com as regras.")
        return None
    print(f"Modelo local {name} escolhe reacoes e escreve reflexoes; as regras julgam tudo.")
    return model


def open_past_life(discoveries: Path, stack: ExitStack) -> PastLife:
    """The mother's tool: the older brain's PostgreSQL/pgvector memory when it holds her
    discoveries, or else the discoveries folder read by words. Only reads either one."""
    folder = OldBrainPastLife(discoveries)
    settings = society_database_settings()
    try:
        with psycopg.connect(
            settings.memory_db_conninfo(), connect_timeout=CONNECT_TIMEOUT_SECONDS
        ) as connection:
            row = connection.execute(COUNT_DISCOVERIES).fetchone()
    except psycopg.Error as error:
        print(f"Sem a memoria do cerebro antigo ({error.__class__.__name__}): a mae le a pasta.")
        return folder
    count = row[0] if row else 0
    if not count:
        print("A memoria do cerebro antigo esta vazia: a mae le a pasta.")
        return folder
    http = stack.enter_context(
        httpx.Client(base_url=settings.ollama_base_url, timeout=settings.ollama_timeout_seconds)
    )
    pool = stack.enter_context(
        create_memory_pool(settings.memory_db_conninfo(), settings.memory_db_timeout_seconds)
    )
    memory = build_discovery_memory(
        pool,
        OllamaTextEmbedder(http, settings.ollama_embedding_model),
        settings.memory_task_prefixes,
        settings.memory_search_mode,
    )
    print(f"A mae consulta {count} descobertas do cerebro antigo pelo PostgreSQL/pgvector.")
    return RagPastLife(memory, settings.memory_recall_min_similarity, folder)


def open_store() -> tuple[PostgresSocietyStore, PostgresSocietyJournal] | None:
    """The project's PostgreSQL with the society's tables added, or None when it is offline:
    the society then runs as before, without keeping its state."""
    settings = society_database_settings()
    try:
        apply_society_schema(settings)
    except psycopg.Error as error:
        print(f"Sem PostgreSQL ({error.__class__.__name__}): a sociedade nao guarda o estado.")
        return None
    print("PostgreSQL ligado: o estado da sociedade fica guardado no banco do projeto.")
    conninfo = settings.memory_db_conninfo()
    return PostgresSocietyStore(conninfo), PostgresSocietyJournal(conninfo)


def read_saved_worlds() -> tuple[PostgresSocietyStore, PostgresSocietyJournal]:
    """The saved worlds, only for reading: no schema is applied and nothing is written, so
    an interview or a report never changes the database. Calls raise psycopg.Error when it
    is offline or has no society tables yet."""
    conninfo = society_database_settings().memory_db_conninfo()
    return PostgresSocietyStore(conninfo), PostgresSocietyJournal(conninfo)


class JournalWriter:
    """Writes the world's journal as it lives. When the database fails, nothing more is written
    until it answers again, and then a checkpoint first, so the journal never has a gap a
    replay would cross."""

    def __init__(self, journal: SocietyJournal, world_id: str, with_model: bool = False) -> None:
        self._journal = journal
        self._world_id = world_id
        self._with_model = with_model
        self._loop: SocialLoop | None = None
        self._broken = False

    def start(self, loop: SocialLoop) -> None:
        self._loop = loop
        self._broken = True
        self._mend()

    def heard(self, event: SocietyEvent) -> None:
        self._mend()
        self.write(Happened(event))

    def write(self, entry: JournalEntry) -> None:
        if self._broken:
            return
        try:
            self._journal.append(self._world_id, entry)
        except psycopg.Error as error:
            self._broken = True
            print(f"Nao consegui escrever o diario ({error.__class__.__name__}).", flush=True)

    def _mend(self) -> None:
        if self._broken and self._loop is not None:
            self._broken = False
            self.write(Checkpoint(self._loop.snapshot(), with_model=self._with_model))


def saving_to(store: SocietyStore, world_id: str) -> StateListener:
    """A failed save is reported and the world goes on; the next event saves it all again."""

    def save(snapshot: SocietySnapshot) -> None:
        try:
            store.save(world_id, snapshot)
        except psycopg.Error as error:
            print(f"Nao consegui guardar o estado ({error.__class__.__name__}).", flush=True)

    return save


def _start_line(resumed: bool, clock: SimTime, world_id: str) -> str:
    if resumed:
        return f"Mundo '{world_id}' retomado em {clock.label()}, com a historia guardada."
    return f"Mundo '{world_id}' comecando do zero."


def society_events_to(session: SocietyWorldSession) -> Callable[[WorldEvent], None]:
    """Only garden events go to the society; anything else from the world is ignored."""

    def receive(event: WorldEvent) -> None:
        if isinstance(event, SocietyEventMessage):
            session.receive(event.to_event())

    return receive


if __name__ == "__main__":
    main()
