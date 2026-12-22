"""Reads the garden society's agent sheets (brain/society/agents/*.json), checked by
Pydantic: an unknown key, a wrong type, a permission that does not exist or a place that
is not in the garden stops the start with a clear message, before any agent lives.
"""

from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field

from src.domain.society.episode import MemorySource
from src.domain.society.profile import Action, Bounds, EmotionalState, Goal, Reaction, Relation
from src.domain.society.sheet import AgentSheet, StartingMemory
from src.infrastructure.settings import PROJECT_ROOT

FOUNDING_SHEETS_DIR = PROJECT_ROOT / "brain" / "society" / "agents"


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class _Goal(_Strict):
    text: str = Field(min_length=1)
    why: str = Field(min_length=1)


class _Feelings(_Strict):
    fear: float = Field(default=0.1, ge=0, le=1)
    curiosity: float = Field(default=0.5, ge=0, le=1)
    hunger: float = Field(default=0.2, ge=0, le=1)
    tiredness: float = Field(default=0.2, ge=0, le=1)


class _Relation(_Strict):
    trusts: float = Field(default=0.5, ge=0, le=1)
    fears: float = Field(default=0.0, ge=0, le=1)
    protects: float = Field(default=0.0, ge=0, le=1)
    influences: float = Field(default=0.0, ge=0, le=1)


class _Memory(_Strict):
    summary: str = Field(min_length=1)
    place: str
    importance: float = Field(ge=0, le=1)
    source: MemorySource = MemorySource.INITIAL


class _Bounds(_Strict):
    cross_needs_company: bool = False
    home: str = ""
    max_minutes_away: int | None = Field(default=None, ge=1)
    active_hours: tuple[int, int] | None = None
    sight_range: int = Field(default=1, ge=1)
    retells_as_doubt: bool = False


class _Reaction(_Strict):
    name: str = Field(min_length=1)
    action: Action
    target: str
    when: tuple[str, ...] = Field(min_length=1)
    priority: int


class AgentSheetFile(_Strict):
    agent_id: str = Field(pattern=r"^[a-z_]+$")
    name: str = Field(min_length=1)
    species: str = Field(min_length=1)
    role: str = Field(min_length=1)
    credulity: float = Field(ge=0, le=1)
    permissions: frozenset[Action]
    start_place: str
    traits: tuple[str, ...] = ()
    fears: tuple[str, ...] = ()
    desires: tuple[str, ...] = ()
    limits: tuple[str, ...] = ()
    speech_style: str = ""
    tendencies: tuple[str, ...] = ()
    goals: tuple[_Goal, ...] = ()
    emotion: _Feelings = _Feelings()
    relations: dict[str, _Relation] = {}
    known_places: tuple[str, ...] = ()
    starting_memories: tuple[_Memory, ...] = ()
    bounds: _Bounds = _Bounds()
    reactions: tuple[str, ...] | None = None
    own_reactions: tuple[_Reaction, ...] = ()

    def to_sheet(self) -> AgentSheet:
        """Raises InvalidSheetError for a place outside the garden or a reaction it cannot do."""
        return AgentSheet(
            agent_id=self.agent_id,
            name=self.name,
            species=self.species,
            role=self.role,
            credulity=self.credulity,
            permissions=self.permissions,
            start_place=self.start_place,
            traits=self.traits,
            fears=self.fears,
            desires=self.desires,
            limits=self.limits,
            speech_style=self.speech_style,
            tendencies=self.tendencies,
            goals=tuple(Goal(g.text, g.why) for g in self.goals),
            emotion=EmotionalState(**self.emotion.model_dump()),
            relations={k: Relation(**r.model_dump()) for k, r in self.relations.items()},
            known_places=self.known_places,
            starting_memories=tuple(
                StartingMemory(m.summary, m.place, m.importance, m.source)
                for m in self.starting_memories
            ),
            bounds=Bounds(**self.bounds.model_dump()),
            reactions=self.reactions,
            own_reactions=tuple(Reaction(**r.model_dump()) for r in self.own_reactions),
        )


def read_sheet(path: Path) -> AgentSheet:
    """Raises pydantic.ValidationError or InvalidSheetError for a broken sheet."""
    return AgentSheetFile.model_validate_json(path.read_text(encoding="utf-8")).to_sheet()


def read_sheets(folder: Path = FOUNDING_SHEETS_DIR) -> list[AgentSheet]:
    """Every sheet in the folder, by file name, so the cast is the same on every start."""
    return [read_sheet(path) for path in sorted(folder.glob("*.json"))]
