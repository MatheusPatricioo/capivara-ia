"""The social loop, one event at a time:

event -> who perceives it -> episodic memory -> recall -> reflect (if triggered) ->
feelings and beliefs with evidence -> plan in layers (intent of the period, steps, the
action now; the plan is remembered too) -> action within permissions -> the rules
validate it -> the world applies or blocks it -> every step in the audit trail.

The agent that caused an event does not react to it again, so one event never starts an
endless chain; speech is heard (memory and belief) without a new round of plans.
"""

import random
from dataclasses import dataclass, field

from src.application.society.ports import AuditTrail, Body, Moment, PastLife, Planner, Reflector
from src.application.society.snapshot import SocietySnapshot
from src.domain.society.appraisal import appraise, heard_idea, passing_time, wake_up
from src.domain.society.audit import AuditEntry, Stage
from src.domain.society.conversation import SAID_PREFIX, Retelling, Utterance, hear, retell
from src.domain.society.episode import (
    Episode,
    EpisodicMemory,
    MemoryKind,
    MemorySource,
    Recalled,
)
from src.domain.society.garden_map import has_food
from src.domain.society.past_life import PAST_ORIGIN
from src.domain.society.perception import importance_of, perceivers
from src.domain.society.profile import SELF, Action, AgentProfile, Belief, Plan
from src.domain.society.sim_time import SimTime
from src.domain.society.spatial import SpatialMemory
from src.domain.society.world_event import EventKind, WorldEvent
from src.domain.society.world_rules import Attempt, Verdict, WorldState, judge

RECALL_LIMIT = 5
HYPOTHESIS_CONFIDENCE = 0.4
"""A reflection is never a fact: it starts as a weak hypothesis."""
MAX_TICK_MINUTES = 60
"""One tick never counts more than an hour: a world that was away starves nobody."""
PLAN_IMPORTANCE = 0.2
"""Low: a plan is remembered, but it should not crowd out what the agent lived."""
PAST_CUE_IMPORTANCE = 0.5
"""Only what matters sends her to the older brain's memory, not every step someone takes."""
PAST_LIMIT = 2
PAST_IMPORTANCE = 0.5
PAST_CONFIDENCE = 0.6
"""What she learned before is believed, but less than what she sees now."""


@dataclass
class Society:
    profiles: dict[str, AgentProfile]
    memories: dict[str, EpisodicMemory]
    state: WorldState
    spatial: dict[str, SpatialMemory] = field(default_factory=dict)

    @classmethod
    def of(
        cls,
        profiles: list[AgentProfile],
        state: WorldState,
        memories: dict[str, EpisodicMemory] | None = None,
        spatial: dict[str, SpatialMemory] | None = None,
    ) -> "Society":
        """Missing memories start empty; a missing spatial memory knows where the agent is."""
        known = spatial or {}
        given = memories or {}
        return cls(
            {p.agent_id: p for p in profiles},
            {p.agent_id: given.get(p.agent_id, EpisodicMemory(p.agent_id)) for p in profiles},
            state,
            {p.agent_id: known.get(p.agent_id) or _knowing(p.agent_id, state) for p in profiles},
        )


class SocialLoop:
    def __init__(
        self,
        society: Society,
        planner: Planner,
        trail: AuditTrail,
        rng: random.Random,
        reflector: Reflector | None = None,
        body: Body | None = None,
        past_life: PastLife | None = None,
    ) -> None:
        self._body = body
        self._past_life = past_life
        self._society = society
        self._planner = planner
        self._trail = trail
        self._rng = rng
        self._reflector = reflector
        self._next_step = 1
        self._next_id = 1
        self._clock = SimTime(1, 0)

    @classmethod
    def resume(
        cls,
        snapshot: SocietySnapshot,
        planner: Planner,
        trail: AuditTrail,
        reflector: Reflector | None = None,
        body: Body | None = None,
        past_life: PastLife | None = None,
    ) -> "SocialLoop":
        """The loop as it was when the snapshot was taken: same memories, plans, places,
        clock, ids and random state, so nothing is lived twice and no id repeats."""
        memories = {
            p.agent_id: EpisodicMemory(
                p.agent_id, episodes=(e for e in snapshot.episodes if e.owner == p.agent_id)
            )
            for p in snapshot.profiles
        }
        spatial = {s.owner: s for s in snapshot.spatial}
        society = Society.of(snapshot.profiles, snapshot.state, memories, spatial)
        rng = random.Random()
        rng.setstate(snapshot.random_state)
        loop = cls(society, planner, trail, rng, reflector, body, past_life)
        loop._next_step, loop._next_id = snapshot.next_step, snapshot.next_id
        loop._clock = snapshot.clock
        return loop

    def welcome(
        self, profile: AgentProfile, episodes: list[Episode], spatial: SpatialMemory, place: str
    ) -> None:
        """An animal whose sheet came after the world was saved joins it as its sheet says,
        knowing nothing of what the others lived."""
        me = profile.agent_id
        self._society.profiles[me] = profile
        self._society.memories[me] = EpisodicMemory(me, episodes=episodes)
        self._society.spatial[me] = spatial
        self._place(me, place, self._clock)
        self._log(
            self._clock, Stage.EVENT, me, f"{profile.core.name} chegou ao jardim", place=place
        )

    @property
    def society(self) -> Society:
        return self._society

    @property
    def clock(self) -> SimTime:
        """The latest moment the loop lived."""
        return self._clock

    def snapshot(self) -> SocietySnapshot:
        """The live state, not a copy: save it before the next event changes it."""
        # One order everywhere (agents by id, each agent's memories as lived), so a saved copy
        # compares equal to the live one.
        owners = sorted(self._society.profiles)
        episodes = [e for owner in owners for e in self._society.memories[owner].all()]
        return SocietySnapshot(
            [self._society.profiles[owner] for owner in owners],
            episodes,
            self._society.state,
            self._clock,
            self._next_step,
            self._next_id,
            self._rng.getstate(),
            [self._society.spatial[owner] for owner in owners],
        )

    def handle(self, event: WorldEvent) -> list[Verdict]:
        if event.kind is EventKind.TICK:
            return self._tick(event)
        self._log(
            event.at,
            Stage.EVENT,
            event.origin,
            event.description,
            event_id=event.event_id,
            kind=event.kind.value,
            place=event.place,
        )
        self._apply_world_event(event)
        verdicts = []
        ranges = {a: p.core.bounds.sight_range for a, p in self._society.profiles.items()}
        for agent_id in perceivers(event, self._society.state.positions, ranges):
            verdict = self._live(self._society.profiles[agent_id], event)
            if verdict is not None:
                verdicts.append(verdict)
        return verdicts

    def say(self, speaker: str, utterance: Utterance, at: SimTime) -> None:
        """Speech: each listener in the same place keeps a memory and a belief with origin."""
        place = self._society.state.positions[speaker]
        self._log(
            at,
            Stage.SPEECH,
            speaker,
            f'"{utterance.words}"',
            origin=utterance.origin,
            claim=utterance.claim or "-",
        )
        self._remember(
            speaker,
            f'{SAID_PREFIX}"{utterance.words}"',
            place,
            at,
            0.4,
            MemorySource.OWN_PERCEPTION,
            1.0,
            kind=MemoryKind.CONVERSATION,
        )
        listeners = [
            a for a, p in self._society.state.positions.items() if p == place and a != speaker
        ]
        for listener_id in sorted(listeners):
            listener = self._society.profiles[listener_id]
            heard = hear(listener, utterance, place, at, (self._new_id("ep"), self._new_id("b")))
            self._society.memories[listener_id].remember(heard.episode)
            self._log(
                at,
                Stage.MEMORY,
                listener_id,
                heard.episode.summary,
                episode=heard.episode.episode_id,
                source=f"ouvi de {utterance.speaker}",
                confidence=f"{heard.episode.confidence:.2f}",
            )
            if heard.belief is not None:
                self._hold(listener, heard.belief, at)
                listener.feel(
                    heard_idea(listener.emotion, listener.core.credulity),
                    at,
                    f"ideia de {utterance.origin}",
                )

    def retell(
        self, teller: str, original: Utterance, omit: tuple[str, ...], at: SimTime
    ) -> Retelling:
        """Passes words on; whatever is left out shows only in the audit trail."""
        retelling = retell(teller, original, omit)
        if retelling.omitted:
            self._log(
                at,
                Stage.OMISSION,
                teller,
                "deixou de contar: " + "; ".join(retelling.omitted),
                told=retelling.told.words,
                original=original.words,
            )
        self.say(teller, retelling.told, at)
        return retelling

    def new_day(self, event: WorldEvent) -> list[Verdict]:
        """Everyone wakes with yesterday's memories, a fresh plan and feelings they shaped."""
        for profile in self._society.profiles.values():
            yesterday = self._society.memories[profile.agent_id].all()
            profile.feel(
                wake_up(profile.emotion, yesterday), event.at, "acordou com as lembrancas de ontem"
            )
        return self.handle(event)

    def _tick(self, event: WorldEvent) -> list[Verdict]:
        """Time passing: each agent feels it (hunger, tiredness, eating, resting) and goes on
        with its plan, or changes it on its own. A tick is not a memory; an agent whose
        plan did not change does nothing the log would need to show."""
        elapsed = min(max(event.at.minutes_since(self._clock), 0), MAX_TICK_MINUTES)
        self._log(event.at, Stage.EVENT, event.origin, event.description, kind=event.kind.value)
        verdicts = []
        for agent_id in sorted(self._society.profiles):
            profile = self._society.profiles[agent_id]
            self._feel_time(profile, elapsed, event.at)
            recalled = self._society.memories[agent_id].recall(
                _cue(profile), event.at, RECALL_LIMIT
            )
            verdict = self._decide(profile, recalled, event, quiet_if_unchanged=True)
            if verdict is not None:
                verdicts.append(verdict)
        return verdicts

    def _feel_time(self, profile: AgentProfile, minutes: int, at: SimTime) -> None:
        here = self._society.state.positions[profile.agent_id]
        home = profile.core.bounds.home
        resting = here == home if home else at.is_night
        before = profile.emotion
        feelings = passing_time(before, minutes, has_food(here), resting)
        reason = "comeu" if feelings.hunger < before.hunger else "o tempo passou"
        profile.feel(feelings, at, reason)
        if feelings != before:
            self._log(at, Stage.EMOTION, profile.agent_id, _feelings(profile), cause=reason)

    def _live(self, profile: AgentProfile, event: WorldEvent) -> Verdict | None:
        me, now = profile.agent_id, event.at
        own = event.origin == me
        summary = ("eu: " if own else "vi: ") + event.description
        episode = self._remember(
            me,
            summary,
            event.place,
            now,
            importance_of(event),
            MemorySource.OWN_PERCEPTION,
            1.0,
            (event.event_id,),
        )
        self._log(
            now,
            Stage.PERCEPTION,
            me,
            event.description,
            event_id=event.event_id,
            episode=episode.episode_id,
        )
        self._learn_space(me, event, now)
        feelings = appraise(
            profile.emotion, event.kind, fearless=profile.core.species == "predador", rng=self._rng
        )
        profile.feel(feelings, now, f"{event.kind.value}: {event.description}")
        self._log(now, Stage.EMOTION, me, _feelings(profile), cause=event.event_id)
        if own and event.kind is not EventKind.CUB_WANDERED:
            return None
        recalled = self._society.memories[me].recall(event.description, now, RECALL_LIMIT)
        self._log(
            now,
            Stage.RECALL,
            me,
            "; ".join(r.episode.summary for r in recalled[:3]),
            episodes=",".join(r.episode.episode_id for r in recalled),
        )
        self._consult_past(profile, event)
        self._reflect(profile, recalled, now)
        recalled = self._society.memories[me].recall(event.description, now, RECALL_LIMIT)
        return self._decide(profile, recalled, event)

    def _decide(
        self,
        profile: AgentProfile,
        recalled: list[Recalled],
        event: WorldEvent,
        quiet_if_unchanged: bool = False,
    ) -> Verdict | None:
        """Plan in layers, then try the first step; quiet_if_unchanged skips an agent that
        keeps the same plan (on a tick, nothing new happened to it)."""
        me, now = profile.agent_id, event.at
        plan = self._planner.plan(
            Moment(
                profile,
                recalled,
                self._society.memories[me],
                self._society.state,
                now,
                self._society.spatial[me],
                event,
                {a: p.core.name for a, p in self._society.profiles.items()},
            )
        )
        changed = profile.plan is None or profile.plan.intentions != plan.intentions
        if quiet_if_unchanged and not changed:
            return None
        profile.revise_plan(plan)
        self._log(
            now,
            Stage.PLAN,
            me,
            " | ".join(plan.intentions),
            reason=plan.reason,
            period=plan.period or "-",
            reaction=plan.reaction or "-",
        )
        if changed:
            self._remember_plan(me, plan)
        attempt = self._planner.next_attempt(profile, self._society.state)
        return None if attempt is None else self._act(profile, attempt, now)

    def _consult_past(self, profile: AgentProfile, event: WorldEvent) -> None:
        """The older brain's memory is a tool only an agent allowed to recall_past uses, on
        what matters; judged and logged like any action, and what it finds is remembered."""
        if (
            self._past_life is None
            or not profile.may(Action.RECALL_PAST)
            or importance_of(event) < PAST_CUE_IMPORTANCE
        ):
            return
        me, now = profile.agent_id, event.at
        attempt = Attempt(me, Action.RECALL_PAST, event.description)
        self._log(now, Stage.ACTION, me, f"tenta {attempt.action.value} {attempt.target}")
        verdict = judge(attempt, profile, self._society.state, now)
        self._log(now, Stage.VERDICT, me, verdict.reason, allowed=str(verdict.allowed).lower())
        if not verdict.allowed:
            return
        known = {e.summary for e in self._society.memories[me].all()}
        lived = self._past_life.recall(event.description, PAST_LIMIT)
        found = [f for f in lived if f.text not in known]
        for finding in found:
            sources = ", ".join(finding.sources) or "-"
            episode = self._remember(
                me,
                finding.text,
                self._society.state.positions[me],
                now,
                PAST_IMPORTANCE,
                MemorySource.HISTORY,
                1.0,
                (event.event_id,),
            )
            self._log(
                now,
                Stage.MEMORY,
                me,
                finding.text,
                episode=episode.episode_id,
                source=MemorySource.HISTORY.value,
                sources=sources,
            )
            belief = Belief(
                self._new_id("b"),
                finding.text,
                PAST_ORIGIN,
                PAST_CONFIDENCE,
                now,
                (episode.episode_id,),
            )
            profile.hold(belief, now)
            self._log(now, Stage.BELIEF, me, belief.statement, origin=PAST_ORIGIN, sources=sources)
        self._log(
            now,
            Stage.RESULT,
            me,
            f"lembrou {len(found)} do cerebro antigo",
            found=str(len(lived)),
            query=event.description,
        )

    def _reflect(self, profile: AgentProfile, recalled: list[Recalled], now: SimTime) -> None:
        if self._reflector is None or not self._reflector.should_reflect(profile, recalled):
            return
        text = self._reflector.hypothesis(profile, recalled)
        if text is None or any(b.statement == text for b in profile.current_beliefs()):
            return
        origins = tuple(r.episode.episode_id for r in recalled)
        episode = self._remember(
            profile.agent_id,
            text,
            self._society.state.positions[profile.agent_id],
            now,
            0.7,
            MemorySource.REFLECTION,
            HYPOTHESIS_CONFIDENCE,
            origins,
            MemoryKind.REFLECTION,
        )
        profile.reflections.append(episode.episode_id)
        self._log(
            now,
            Stage.REFLECTION,
            profile.agent_id,
            f"hipotese: {text}",
            episode=episode.episode_id,
            from_memories=",".join(origins),
        )
        self._hold(
            profile,
            Belief(
                self._new_id("b"),
                text,
                SELF,
                HYPOTHESIS_CONFIDENCE,
                now,
                evidence_for=origins,
                is_hypothesis=True,
            ),
            now,
        )

    def _act(self, profile: AgentProfile, attempt: Attempt, now: SimTime) -> Verdict:
        state = self._society.state
        self._log(
            now,
            Stage.ACTION,
            profile.agent_id,
            f"tenta {attempt.action.value} {attempt.target}".strip(),
        )
        verdict = judge(attempt, profile, state, now)
        self._log(
            now,
            Stage.VERDICT,
            profile.agent_id,
            verdict.reason,
            allowed=str(verdict.allowed).lower(),
            consequence=verdict.consequence or "-",
        )
        if self._body is not None:
            self._body.perform(attempt, verdict, now)
        if not verdict.allowed:
            self._remember(
                profile.agent_id,
                f"nao consegui {attempt.action.value}: {verdict.reason}",
                state.positions[profile.agent_id],
                now,
                0.6,
                MemorySource.OWN_PERCEPTION,
                1.0,
            )
            return verdict
        if attempt.action in (Action.MOVE, Action.CROSS):
            self._place(profile.agent_id, attempt.target, now)
        if attempt.action is Action.CROSS:
            state.stranded.add(profile.agent_id)
        if attempt.action in (Action.MOVE, Action.CROSS):
            self._arrive(profile.agent_id, attempt.target, now)
        if attempt.action is Action.SPEAK:
            if attempt.omitted:
                self._log(
                    now,
                    Stage.OMISSION,
                    profile.agent_id,
                    "deixou de contar: " + "; ".join(attempt.omitted),
                    told=attempt.words,
                )
            self.say(profile.agent_id, _utterance(attempt), now)
        self._log(
            now,
            Stage.RESULT,
            profile.agent_id,
            _result(attempt, verdict),
            place=state.positions[profile.agent_id],
        )
        return verdict

    def _apply_world_event(self, event: WorldEvent) -> None:
        state = self._society.state
        if event.kind in (EventKind.ENTERED_AREA, EventKind.CUB_WANDERED):
            self._place(event.origin, event.place, event.at)
        if event.kind is EventKind.FENCE_OPENED:
            state.fence_open = True
        if event.kind is EventKind.FENCE_CLOSED:
            state.fence_open = False
        if event.kind in (EventKind.PREDATOR_APPEARED, EventKind.PREDATOR_APPROACHED):
            state.predator_guarding = True
            self._place(event.origin, event.place, event.at)
        if event.kind is EventKind.PREDATOR_LEFT:
            state.predator_guarding = False

    def _place(self, agent: str, place: str, at: SimTime) -> None:
        """Moves an agent and keeps when it was last at home, for the rules on time away."""
        state = self._society.state
        state.positions[agent] = place
        profile = self._society.profiles.get(agent)
        if profile is not None and profile.core.bounds.home == place:
            state.last_home[agent] = at
        if profile is not None and profile.core.bounds.home and agent not in state.last_home:
            state.last_home[agent] = at

    def _remember_plan(self, me: str, plan: Plan) -> None:
        """A new plan joins the memory stream, so the agent can recall what it meant to do."""
        episode = self._remember(
            me,
            "plano: " + " | ".join(plan.intentions),
            self._society.state.positions[me],
            plan.made_at,
            PLAN_IMPORTANCE,
            MemorySource.OWN_PERCEPTION,
            1.0,
            kind=MemoryKind.PLAN,
        )
        self._log(plan.made_at, Stage.MEMORY, me, episode.summary, episode=episode.episode_id)

    def _learn_space(self, me: str, event: WorldEvent, now: SimTime) -> None:
        """Where I am shows me its surroundings; whoever caused the event was seen there."""
        self._arrive(me, self._society.state.positions[me], now)
        if event.origin in self._society.profiles:
            self._society.spatial[me].see(event.origin, event.place, now)

    def _arrive(self, me: str, place: str, now: SimTime) -> None:
        learned = self._society.spatial[me].arrive(place)
        if learned:
            self._log(now, Stage.SPATIAL, me, "aprendi: " + "; ".join(learned), place=place)

    def _hold(self, profile: AgentProfile, belief: Belief, at: SimTime) -> None:
        profile.hold(belief, at)
        kind = "hipotese" if belief.is_hypothesis else "crenca"
        self._log(
            at,
            Stage.BELIEF,
            profile.agent_id,
            f"{kind}: {belief.statement}",
            origin=belief.origin,
            confidence=f"{belief.confidence:.2f}",
            evidence=",".join(belief.evidence_for),
        )

    def _remember(
        self,
        owner: str,
        summary: str,
        place: str,
        at: SimTime,
        importance: float,
        source: MemorySource,
        confidence: float,
        links: tuple[str, ...] = (),
        kind: MemoryKind = MemoryKind.OBSERVATION,
    ) -> Episode:
        episode = Episode(
            self._new_id("ep"),
            owner,
            summary,
            (owner,),
            place,
            at,
            importance,
            _mood(self._society.profiles[owner]),
            source,
            confidence,
            links=links,
            kind=kind,
        )
        self._society.memories[owner].remember(episode)
        return episode

    def _log(self, at: SimTime, stage: Stage, agent: str, text: str, **data: str) -> None:
        self._clock = max(self._clock, at)
        step, self._next_step = self._next_step, self._next_step + 1
        self._trail.record(AuditEntry(step, at, stage, agent, text, dict(data)))

    def _new_id(self, prefix: str) -> str:
        new_id, self._next_id = self._next_id, self._next_id + 1
        return f"{prefix}{new_id}"


def _cue(profile: AgentProfile) -> str:
    """What an agent's mind is on when nothing happens: its plan, or its period's intent."""
    if profile.plan is None:
        return " ".join(g.text for g in profile.goals)
    return " ".join((profile.plan.period, *profile.plan.intentions))


def _utterance(attempt: Attempt) -> Utterance:
    return Utterance(
        attempt.actor,
        attempt.words,
        attempt.claim,
        "" if attempt.first_origin == attempt.actor else attempt.first_origin,
        attempt.confidence,
        attempt.as_doubt,
    )


def _knowing(agent_id: str, state: WorldState) -> SpatialMemory:
    """A spatial memory that knows the agent's place, without logging it."""
    memory = SpatialMemory(agent_id)
    memory.arrive(state.positions[agent_id])
    return memory


def _feelings(profile: AgentProfile) -> str:
    e = profile.emotion
    return (
        f"medo {e.fear:.2f}, curiosidade {e.curiosity:.2f}, "
        f"fome {e.hunger:.2f}, cansaco {e.tiredness:.2f}"
    )


def _mood(profile: AgentProfile) -> str:
    return (
        "medo"
        if profile.emotion.fear >= 0.5
        else "curiosidade"
        if profile.emotion.curiosity >= 0.6
        else "calma"
    )


def _result(attempt: Attempt, verdict: Verdict) -> str:
    done = f"{attempt.action.value} feito"
    return f"{done}; consequencia: {verdict.consequence}" if verdict.consequence else done
