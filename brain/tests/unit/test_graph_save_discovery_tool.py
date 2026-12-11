"""The reviewer, the save and the artist as a LangGraph graph: the same behavior as
SaveDiscoveryTool."""

from datetime import date

import pytest

from src.application.drawing_artist import SavedDrawing
from src.application.langgraph_flow import GraphSaveDiscoveryTool
from src.application.review_gate import ReviewGate
from src.application.tools.seen_sources import SeenSources
from src.domain.discovery import Discovery
from src.domain.drawing import Drawing, Point, Stroke
from src.domain.tool import ToolError
from tests.fakes.source_reviewers import (
    APPROVING,
    REJECTING,
    BrokenSourceReviewer,
    CannedSourceReviewer,
)

TODAY = date(2026, 11, 22)
SAVED_FILE_NAME = "2026-11-22-capivaras-nadam.md"
SEARCHED_URLS = ["https://example.com/swim"]
ARGUMENTS: dict[str, object] = {
    "title": "Capivaras nadam",
    "topic": "capivaras",
    "summary": "Capivaras prendem a respiração por cinco minutos.",
    "sources": SEARCHED_URLS,
}
FOLLOW_UP = "Want to suggest something for your world?"
SAVED_DRAWING = SavedDrawing(
    drawing=Drawing(title="Capivaras nadam", strokes=(Stroke(points=(Point(1, 2), Point(3, 4))),)),
    file_name="2026-11-22-capivaras-nadam.png",
)


class InMemoryDiscoveryRepository:
    def __init__(self) -> None:
        self.saved_discoveries: list[Discovery] = []

    def save(self, discovery: Discovery) -> str:
        self.saved_discoveries.append(discovery)
        return SAVED_FILE_NAME


class RecordingIllustrator:
    def __init__(self) -> None:
        self.offered_discoveries: list[Discovery] = []

    def illustrate(self, discovery: Discovery) -> SavedDrawing | None:
        self.offered_discoveries.append(discovery)
        return SAVED_DRAWING


def gate_with(reviewer: CannedSourceReviewer | BrokenSourceReviewer) -> ReviewGate:
    return ReviewGate(reviewer, min_supported_share=0.6, max_rounds=2)


@pytest.fixture
def repository() -> InMemoryDiscoveryRepository:
    return InMemoryDiscoveryRepository()


@pytest.fixture
def seen_sources() -> SeenSources:
    sources = SeenSources()
    sources.remember(SEARCHED_URLS)
    return sources


@pytest.fixture
def illustrator() -> RecordingIllustrator:
    return RecordingIllustrator()


def tool_reviewed_by(
    gate: ReviewGate,
    repository: InMemoryDiscoveryRepository,
    seen_sources: SeenSources,
    illustrator: RecordingIllustrator,
) -> GraphSaveDiscoveryTool:
    return GraphSaveDiscoveryTool(
        repository,
        seen_sources,
        today=lambda: TODAY,
        illustrate=illustrator.illustrate,
        follow_up=FOLLOW_UP,
        review_gate=gate,
    )


@pytest.fixture
def approving_tool(
    repository: InMemoryDiscoveryRepository,
    seen_sources: SeenSources,
    illustrator: RecordingIllustrator,
) -> GraphSaveDiscoveryTool:
    return tool_reviewed_by(
        gate_with(CannedSourceReviewer(APPROVING)), repository, seen_sources, illustrator
    )


@pytest.fixture
def rejecting_tool(
    repository: InMemoryDiscoveryRepository,
    seen_sources: SeenSources,
    illustrator: RecordingIllustrator,
) -> GraphSaveDiscoveryTool:
    return tool_reviewed_by(
        gate_with(CannedSourceReviewer(REJECTING)), repository, seen_sources, illustrator
    )


def test_is_offered_to_the_model_as_save_discovery(approving_tool: GraphSaveDiscoveryTool) -> None:
    assert approving_tool.definition.name == "save_discovery"


def test_saves_an_approved_discovery(
    approving_tool: GraphSaveDiscoveryTool, repository: InMemoryDiscoveryRepository
) -> None:
    approving_tool.run(ARGUMENTS)

    assert [discovery.title for discovery in repository.saved_discoveries] == ["Capivaras nadam"]


def test_tells_her_the_file_the_drawing_and_the_follow_up(
    approving_tool: GraphSaveDiscoveryTool,
) -> None:
    result = approving_tool.run(ARGUMENTS)

    assert result == (
        f"Saved as {SAVED_FILE_NAME}. Then you sketched it on your computer with 1 stroke(s), "
        f"saved as {SAVED_DRAWING.file_name}. {FOLLOW_UP}"
    )


def test_the_artist_draws_the_saved_discovery(
    approving_tool: GraphSaveDiscoveryTool,
    repository: InMemoryDiscoveryRepository,
    illustrator: RecordingIllustrator,
) -> None:
    approving_tool.run(ARGUMENTS)

    assert illustrator.offered_discoveries == repository.saved_discoveries


def test_a_rejection_goes_back_to_her_with_the_facts_without_a_source(
    rejecting_tool: GraphSaveDiscoveryTool,
) -> None:
    with pytest.raises(ToolError, match="vivem dez anos"):
        rejecting_tool.run(ARGUMENTS)


def test_a_rejected_discovery_is_not_saved(
    rejecting_tool: GraphSaveDiscoveryTool, repository: InMemoryDiscoveryRepository
) -> None:
    with pytest.raises(ToolError):
        rejecting_tool.run(ARGUMENTS)

    assert repository.saved_discoveries == []


def test_a_rejected_discovery_is_not_drawn(
    rejecting_tool: GraphSaveDiscoveryTool, illustrator: RecordingIllustrator
) -> None:
    with pytest.raises(ToolError):
        rejecting_tool.run(ARGUMENTS)

    assert illustrator.offered_discoveries == []


def test_after_the_last_round_she_is_told_to_not_save_this_time(
    rejecting_tool: GraphSaveDiscoveryTool,
) -> None:
    with pytest.raises(ToolError):
        rejecting_tool.run(ARGUMENTS)

    with pytest.raises(ToolError, match="Do not save this discovery this time"):
        rejecting_tool.run(ARGUMENTS)


def test_a_broken_reviewer_lets_the_discovery_through(
    repository: InMemoryDiscoveryRepository,
    seen_sources: SeenSources,
    illustrator: RecordingIllustrator,
) -> None:
    gate = gate_with(BrokenSourceReviewer())
    tool = tool_reviewed_by(gate, repository, seen_sources, illustrator)

    tool.run(ARGUMENTS)

    assert len(repository.saved_discoveries) == 1


def test_a_source_she_did_not_search_is_refused_before_the_review(
    approving_tool: GraphSaveDiscoveryTool, repository: InMemoryDiscoveryRepository
) -> None:
    with pytest.raises(ToolError, match="did not come from your web_search results"):
        approving_tool.run({**ARGUMENTS, "sources": ["https://example.com/made-up"]})

    assert repository.saved_discoveries == []


def test_without_a_reviewer_it_saves_at_once(
    repository: InMemoryDiscoveryRepository, seen_sources: SeenSources
) -> None:
    tool = GraphSaveDiscoveryTool(repository, seen_sources, today=lambda: TODAY)

    assert tool.run(ARGUMENTS) == f"Saved as {SAVED_FILE_NAME}."
