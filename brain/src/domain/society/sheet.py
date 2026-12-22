"""An agent's sheet: everything that makes one animal of the garden, as data. A new animal
joins the society with a new sheet and no new code: who it is (personality, fears,
desires, limits, permissions, way of speaking, tendencies), what it wants, how it feels and
sees the others when it starts, where it starts, what places it already knows, what it
already remembers, the limits the world holds it to and how it reacts: the initial
reaction vocabulary, or the part of it the sheet picks, plus reactions of its own.
"""

from dataclasses import dataclass, field

from src.domain.society.episode import Episode, MemoryKind, MemorySource
from src.domain.society.garden_map import PLACES
from src.domain.society.profile import (
    Action,
    AgentCore,
    AgentProfile,
    Bounds,
    EmotionalState,
    Goal,
    Reaction,
    Relation,
)
from src.domain.society.reaction import INITIAL_VOCABULARY, SITUATIONS, TARGETS
from src.domain.society.sim_time import SimTime
from src.domain.society.spatial import SpatialMemory

SHEET_TIME = SimTime(1, 0)
"""When a sheet's starting memories count as lived: before the first day begins."""
STARTING_SOURCES = frozenset({MemorySource.INITIAL, MemorySource.HISTORY})


class InvalidSheetError(ValueError):
    """A sheet that would put an agent somewhere that does not exist, or out of range."""


@dataclass(frozen=True)
class StartingMemory:
    summary: str
    place: str
    importance: float
    source: MemorySource = MemorySource.INITIAL
    """INITIAL for what the sheet gives it, HISTORY for what it lived in the older brain."""


@dataclass(frozen=True)
class AgentSheet:
    agent_id: str
    name: str
    species: str
    role: str
    """Picks a planner's rules when it has some for this role; any other role is planned
    from the sheet alone (fears, tendencies)."""
    credulity: float
    permissions: frozenset[Action]
    start_place: str
    traits: tuple[str, ...] = ()
    fears: tuple[str, ...] = ()
    desires: tuple[str, ...] = ()
    limits: tuple[str, ...] = ()
    speech_style: str = ""
    tendencies: tuple[str, ...] = ()
    goals: tuple[Goal, ...] = ()
    emotion: EmotionalState = field(default_factory=EmotionalState)
    relations: dict[str, Relation] = field(default_factory=dict)
    known_places: tuple[str, ...] = ()
    starting_memories: tuple[StartingMemory, ...] = ()
    bounds: Bounds = field(default_factory=Bounds)
    reactions: tuple[str, ...] | None = None
    """Names picked from the initial vocabulary; None takes all it is permitted."""
    own_reactions: tuple[Reaction, ...] = ()

    def __post_init__(self) -> None:
        home = (self.bounds.home,) if self.bounds.home else ()
        unknown = {
            self.start_place,
            *self.known_places,
            *home,
            *(m.place for m in self.starting_memories),
        }
        if not unknown <= PLACES:
            raise InvalidSheetError(
                f"{self.agent_id}: lugar inexistente {sorted(unknown - PLACES)}"
            )
        values = [self.credulity, *(m.importance for m in self.starting_memories)]
        if any(not 0.0 <= value <= 1.0 for value in values):
            raise InvalidSheetError(f"{self.agent_id}: valores devem ficar entre 0 e 1")
        if any(m.source not in STARTING_SOURCES for m in self.starting_memories):
            raise InvalidSheetError(f"{self.agent_id}: memoria inicial com origem invalida")
        self._check_reactions()
        if self.bounds.sight_range < 1:
            raise InvalidSheetError(f"{self.agent_id}: alcance de visao menor que 1")
        hours = self.bounds.active_hours or ()
        if any(not 0 <= hour <= 23 for hour in hours):
            raise InvalidSheetError(f"{self.agent_id}: horario fora de 0 a 23")

    def _check_reactions(self) -> None:
        known = {r.name for r in INITIAL_VOCABULARY}
        picked = set(self.reactions or ())
        if not picked <= known:
            raise InvalidSheetError(f"{self.agent_id}: reacao inexistente {sorted(picked - known)}")
        for reaction in self.own_reactions:
            if reaction.action not in self.permissions:
                raise InvalidSheetError(
                    f"{self.agent_id}: a reacao {reaction.name} pede {reaction.action}, "
                    "sem permissao"
                )
            if reaction.target not in TARGETS or not set(reaction.when) <= SITUATIONS:
                raise InvalidSheetError(
                    f"{self.agent_id}: a reacao {reaction.name} tem alvo ou situacao invalida"
                )

    def vocabulary(self) -> tuple[Reaction, ...]:
        """The initial reactions it picked and is permitted, then its own."""
        picked = [
            r
            for r in INITIAL_VOCABULARY
            if (self.reactions is None or r.name in self.reactions) and r.action in self.permissions
        ]
        return (*picked, *self.own_reactions)

    def profile(self) -> AgentProfile:
        core = AgentCore(
            agent_id=self.agent_id,
            name=self.name,
            species=self.species,
            role=self.role,
            traits=self.traits,
            limits=self.limits,
            permissions=self.permissions,
            credulity=self.credulity,
            fears=self.fears,
            desires=self.desires,
            speech_style=self.speech_style,
            tendencies=self.tendencies,
            bounds=self.bounds,
            reactions=self.vocabulary(),
        )
        return AgentProfile(core, self.goals, self.emotion, dict(self.relations))

    def episodes(self) -> list[Episode]:
        return [
            Episode(
                episode_id=f"ini-{self.agent_id}-{number}",
                owner=self.agent_id,
                summary=memory.summary,
                participants=(self.agent_id,),
                place=memory.place,
                at=SHEET_TIME,
                importance=memory.importance,
                emotion="calma",
                source=memory.source,
                confidence=1.0,
                kind=MemoryKind.OBSERVATION,
            )
            for number, memory in enumerate(self.starting_memories, start=1)
        ]

    def spatial_memory(self) -> SpatialMemory:
        memory = SpatialMemory(self.agent_id)
        for place in (self.start_place, *self.known_places):
            memory.arrive(place)
        return memory
