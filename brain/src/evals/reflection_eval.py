"""Measures her reflections on fixed groups of discoveries: does she reflect at all, does
each idea connect two or more discoveries, and is each idea backed by what they say?

The last one reuses the faithfulness judge: the cited discoveries are the "pages" and
the reflection is the summary. A reflection is a generalization, so a claim the judge
cannot quote is not always invented; read the unsupported claims in the report."""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from statistics import mean

from pydantic import BaseModel

from src.application.reflect_on_discoveries import ReflectOnDiscoveries
from src.domain.discovery import Discovery, DiscoveryStorageError
from src.domain.language_model import LanguageModelError, StructuredLanguageModel
from src.domain.reflection import (
    Reflection,
    ReflectionSchedule,
    ReflectionUnavailableError,
    reflection_as_discovery,
)
from src.evals.faithfulness_judge import FaithfulnessJudge, FaithfulnessVerdict, JudgeError
from src.evals.language_check import looks_portuguese

CASE_DATE = date(2026, 12, 4)


class CaseDiscovery(BaseModel):
    title: str
    topic: str
    summary: str


class ReflectionCase(BaseModel):
    name: str
    discoveries: list[CaseDiscovery]

    def file_names(self) -> list[str]:
        return [f"{number:02d}.md" for number in range(1, len(self.discoveries) + 1)]


class ReflectionCaseSet(BaseModel):
    cases: list[ReflectionCase]

    @classmethod
    def load(cls, path: Path) -> "ReflectionCaseSet":
        return cls.model_validate_json(path.read_text(encoding="utf-8"))


class _CaseArchive:
    """The case's discoveries as if they were saved files, the oldest first."""

    def __init__(self, case: ReflectionCase) -> None:
        self._discoveries = {
            file_name: Discovery(item.title, item.topic, item.summary, (), CASE_DATE)
            for file_name, item in zip(case.file_names(), case.discoveries, strict=True)
        }

    def saved_file_names(self) -> list[str]:
        return list(self._discoveries)

    def read(self, file_name: str) -> Discovery:
        if file_name not in self._discoveries:
            raise DiscoveryStorageError(f"no discovery {file_name} in this case")
        return self._discoveries[file_name]


class _ForgetfulJournal:
    """Keeps nothing: every case starts as if she never reflected."""

    def last_considered(self) -> str | None:
        return None

    def save(self, reflections: Sequence[Reflection], considered_up_to: str) -> list[str]:
        return [f"reflexao-{number}.md" for number in range(len(reflections))]


@dataclass(frozen=True)
class JudgedReflection:
    reflection: Reflection
    verdict: FaithfulnessVerdict | None
    """None when the judge gave no verdict."""

    @property
    def connects(self) -> bool:
        return len(self.reflection.based_on) >= 2

    @property
    def in_portuguese(self) -> bool:
        return looks_portuguese(self.reflection.insight)


@dataclass(frozen=True)
class ReflectionRun:
    case: ReflectionCase
    judged: tuple[JudgedReflection, ...]
    failed: bool
    """True when she could not reflect (model offline, answer out of shape)."""


def run_reflection_case(
    case: ReflectionCase,
    language_model: StructuredLanguageModel,
    instructions: str,
    judge: FaithfulnessJudge,
) -> ReflectionRun:
    try:
        reflections = reflect_on(case, language_model, instructions)
    except ReflectionUnavailableError:
        return ReflectionRun(case, (), failed=True)
    archive = _CaseArchive(case)
    judged = tuple(_judged(item, archive, judge) for item in reflections)
    return ReflectionRun(case, judged, failed=False)


def reflect_on(
    case: ReflectionCase, language_model: StructuredLanguageModel, instructions: str
) -> list[Reflection]:
    """What she writes about the case's discoveries, as the live code would keep it.
    Raises ReflectionUnavailableError when she could not reflect."""
    return ReflectOnDiscoveries(
        archive=_CaseArchive(case),
        journal=_ForgetfulJournal(),
        schedule=ReflectionSchedule(every_discoveries=len(case.discoveries)),
        language_model=language_model,
        instructions=instructions,
        today=lambda: CASE_DATE,
    ).reflect()


def _judged(
    reflection: Reflection, archive: _CaseArchive, judge: FaithfulnessJudge
) -> JudgedReflection:
    cited = [archive.read(file_name) for file_name in reflection.based_on]
    evidence = "\n\n".join(f"{discovery.title}\n{discovery.summary}" for discovery in cited)
    try:
        verdict = judge.judge(reflection_as_discovery(reflection), evidence)
    except (JudgeError, LanguageModelError):
        verdict = None
    return JudgedReflection(reflection, verdict)


@dataclass(frozen=True)
class ReflectionSummary:
    runs_with_reflection: int
    runs_total: int
    connecting: int
    in_portuguese: int
    reflections_total: int
    mean_faithfulness: float | None

    @classmethod
    def of(cls, runs: Sequence[ReflectionRun]) -> "ReflectionSummary":
        judged = [item for run in runs for item in run.judged]
        scores = [item.verdict.score for item in judged if item.verdict is not None]
        return cls(
            runs_with_reflection=sum(bool(run.judged) for run in runs),
            runs_total=len(runs),
            connecting=sum(item.connects for item in judged),
            in_portuguese=sum(item.in_portuguese for item in judged),
            reflections_total=len(judged),
            mean_faithfulness=mean(scores) if scores else None,
        )
