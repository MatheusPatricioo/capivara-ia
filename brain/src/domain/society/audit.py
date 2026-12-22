"""The audit trail: one entry per step of the loop, so every important action can be
told with proof (event, perception, memory used, reflection, plan, action, verdict,
result, omissions)."""

from dataclasses import dataclass, field
from enum import StrEnum

from src.domain.society.sim_time import SimTime


class Stage(StrEnum):
    EVENT = "evento"
    PERCEPTION = "percepcao"
    MEMORY = "memoria"
    RECALL = "lembranca usada"
    REFLECTION = "reflexao"
    BELIEF = "crenca"
    EMOTION = "emocao"
    PLAN = "plano"
    ACTION = "acao"
    VERDICT = "validacao"
    RESULT = "resultado"
    SPEECH = "fala"
    OMISSION = "omissao"
    SPATIAL = "memoria espacial"


@dataclass(frozen=True)
class AuditEntry:
    step: int
    at: SimTime
    stage: Stage
    agent: str
    text: str
    data: dict[str, str] = field(default_factory=dict)

    def as_record(self) -> dict[str, object]:
        return {
            "step": self.step,
            "day": self.at.day,
            "minute": self.at.minute,
            "stage": self.stage.value,
            "agent": self.agent,
            "text": self.text,
            "data": self.data,
        }

    def narrated(self) -> str:
        """One readable line, in Portuguese, for whoever tells the story."""
        who = self.agent or "mundo"
        proof = ", ".join(f"{key}={value}" for key, value in sorted(self.data.items()))
        tail = f"  [{proof}]" if proof else ""
        head = f"#{self.step:03d} {self.at.label()} | {self.stage.value:<15}"
        return f"{head} | {who}: {self.text}{tail}"
