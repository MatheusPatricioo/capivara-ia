from pathlib import Path

import pytest

from studio.export_commands import VideoCut
from studio.plan_import import plan_summary
from studio.reels_importing import ImportPlan

WALK = VideoCut(Path("passeio.mp4"), 0.0, 27.6, has_sound=True)
FOLDERS_PIECE = VideoCut(Path("pastas.mp4"), 12.0, 2.0, has_sound=False)


@pytest.fixture
def summary() -> dict[str, object]:
    """A 34 s narration over 29.6 s of video: 4.4 s missing."""
    return plan_summary(ImportPlan((WALK, FOLDERS_PIECE), narration_seconds=34.0))


def test_the_summary_lists_each_piece_length(summary: dict[str, object]) -> None:
    assert summary["pieces"] == [27.6, 2.0]


def test_the_summary_tells_the_missing_video_rounded(summary: dict[str, object]) -> None:
    assert summary["missing_video_seconds"] == 4.4


def test_without_music_its_length_is_null(summary: dict[str, object]) -> None:
    assert summary["music_seconds"] is None


def test_without_a_separate_narration_its_length_is_null() -> None:
    summary = plan_summary(ImportPlan((WALK,), narration_seconds=None))

    assert summary["narration_seconds"] is None
