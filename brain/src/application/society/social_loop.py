"""The social loop, one event at a time:

event -> who perceives it -> episodic memory -> recall -> reflect (if triggered) ->
feelings and beliefs with evidence -> plan -> action within permissions -> the rules
validate it -> the world applies or blocks it -> every step in the audit trail.

The agent that caused an event does not react to it again, so one event never starts an
endless chain; speech is heard (memory and belief) without a new round of plans.
"""

import itertools
import random
from dataclasses import dataclass

from src.application.society.ports import AuditTrail, Body, Planner, Reflector
from src.domain.society.appraisal import appraise, heard_idea, wake_up
from src.domain.society.audit import AuditEntry, Stage
from src.domain.society.conversation import SAID_PREFIX, Retelling, Utterance, hear, retell
from src.domain.society.episode import Episode, EpisodicMemory, MemorySource, Recalled
from src.domain.society.perception import importance_of, perceivers
from src.domain.society.profile import SELF, Action, AgentProfile, Belief
from src.domain.society.sim_time import SimTime
from src.domain.society.world_event import EventKind, WorldEvent
from src.domain.society.world_rules import Attempt, Verdict, WorldState, judge

RECALL_LIMIT = 5
HYPOTHESIS_CONFIDENCE = 0.4
"""A reflection is never a fact: it starts as a weak hypothesis."""


@dataclass
class Society:
    profiles: dict[str, AgentProfile]
    memories: dict[str, EpisodicMemory]
    state: WorldState

    @classmethod
    def of(cls, profiles: list[AgentProfile], state: WorldState) -> "Society":
        return cls(
            {p.agent_id: p for p in profiles},
            {p.agent_id: EpisodicMemory(p.agent_id) for p in profiles},
            state,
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
    ) -> None:
        self._body = body
        self._society = society
        self._planner = planner
        self._trail = trail
        self._rng = rng
        self._reflector = reflector
        self._steps = itertools.count(1)
        self._ids = itertools.count(1)

    @property
    def society(self) -> Society:
        return self._society

    def handle(self, event: WorldEvent) -> list[Verdict]:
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
        for agent_id in perceivers(event, self._society.state.positions):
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
        self._reflect(profile, recalled, now)
        recalled = self._society.memories[me].recall(event.description, now, RECALL_LIMIT)
        plan = self._planner.plan(
            profile, recalled, self._society.memories[me], self._society.state, now
        )
        profile.revise_plan(plan)
        self._log(now, Stage.PLAN, me, " | ".join(plan.intentions), reason=plan.reason)
        attempt = self._planner.next_attempt(profile, self._society.state)
        return None if attempt is None else self._act(profile, attempt, now)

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
        verdict = judge(attempt, profile, state, now.is_night)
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
        if attempt.action is Action.MOVE:
            state.positions[profile.agent_id] = attempt.target
        if attempt.action is Action.CROSS:
            state.positions[profile.agent_id] = attempt.target
            state.stranded.add(profile.agent_id)
        if attempt.action is Action.SPEAK:
            self.say(
                profile.agent_id, Utterance(profile.agent_id, attempt.words, attempt.claim), now
            )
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
            state.positions[event.origin] = event.place
        if event.kind is EventKind.FENCE_OPENED:
            state.fence_open = True
        if event.kind is EventKind.FENCE_CLOSED:
            state.fence_open = False
        if event.kind in (EventKind.PREDATOR_APPEARED, EventKind.PREDATOR_APPROACHED):
            state.predator_guarding = True
            state.positions[event.origin] = event.place
        if event.kind is EventKind.PREDATOR_LEFT:
            state.predator_guarding = False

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
        )
        self._society.memories[owner].remember(episode)
        return episode

    def _log(self, at: SimTime, stage: Stage, agent: str, text: str, **data: str) -> None:
        self._trail.record(AuditEntry(next(self._steps), at, stage, agent, text, dict(data)))

    def _new_id(self, prefix: str) -> str:
        return f"{prefix}{next(self._ids)}"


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
