from pathlib import Path

import pytest

from studio.captions import CaptionBlock, Word
from studio.clip_folder import ClipFolder
from studio.export_commands import selection_expression
from studio.finalizing import ToolOutput
from studio.mix_levels import MixLevels, load_mix_levels, save_mix_levels
from studio.reels_take import ReelsTake
from studio.reels_tightening import (
    FRAME_SECONDS,
    Segment,
    TimeMap,
    kept_segments,
    parse_silences,
    remap_blocks,
    remap_words,
    tighten_take,
)

MUSIC_BYTES = b"RIFF the song"


class FileWritingRunner:
    """Answers like ffmpeg: no silence found, and a small file wherever a command writes one."""

    def run(self, arguments: list[str], cwd: Path | None = None) -> ToolOutput:
        if arguments[-1] != "-":
            Path(arguments[-1]).write_bytes(b"part")
        return ToolOutput("", "")


@pytest.fixture
def take_with_music(tmp_path: Path) -> ReelsTake:
    """A take with a song and its own mix levels."""
    for suffix in [".mp4", ".video.mp4", ".voice.wav"]:
        (tmp_path / f"reels-1{suffix}").write_bytes(b"part")
    (tmp_path / "reels-1.music.wav").write_bytes(MUSIC_BYTES)
    save_mix_levels(MixLevels(music_percent=45), tmp_path / "reels-1")
    return ReelsTake.from_mixed(tmp_path / "reels-1.mp4")


def test_the_shorter_take_keeps_the_song_as_it_is(
    take_with_music: ReelsTake, tmp_path: Path
) -> None:
    tight_path, _ = tighten_take(take_with_music, tmp_path, 10.0, "ffmpeg", FileWritingRunner())

    assert tight_path.with_name("reels-1-curto.music.wav").read_bytes() == MUSIC_BYTES


def test_the_shorter_take_keeps_the_mix_levels(take_with_music: ReelsTake, tmp_path: Path) -> None:
    tight_path, _ = tighten_take(take_with_music, tmp_path, 10.0, "ffmpeg", FileWritingRunner())

    assert load_mix_levels(ClipFolder(tight_path, tmp_path).path).music_percent == 45


SILENCEDETECT_OUTPUT = """[silencedetect @ 0001] silence_start: 0
[silencedetect @ 0001] silence_end: 3.4 | silence_duration: 3.4
[silencedetect @ 0001] silence_start: 6.9
[silencedetect @ 0001] silence_end: 8.3 | silence_duration: 1.4
[silencedetect @ 0001] silence_start: 9.5
"""


def test_reads_the_silences_and_closes_the_last_one_at_the_end() -> None:
    assert parse_silences(SILENCEDETECT_OUTPUT, 10.0) == [
        Segment(0.0, 3.4),
        Segment(6.9, 8.3),
        Segment(9.5, 10.0),
    ]


def test_a_long_pause_keeps_a_short_breath() -> None:
    kept = kept_segments(10.0, [Segment(4.0, 6.0)], kept_pause=0.2, edge=0.1)

    assert kept[0].end == pytest.approx(4.1, abs=FRAME_SECONDS)
    assert kept[1].start == pytest.approx(5.9, abs=FRAME_SECONDS)


def test_the_silence_before_the_first_word_keeps_only_the_edge() -> None:
    kept = kept_segments(10.0, [Segment(0.0, 3.0)], kept_pause=0.2, edge=0.1)

    assert kept[0].start == pytest.approx(2.9, abs=FRAME_SECONDS)


def test_the_silence_after_the_last_word_keeps_only_the_edge() -> None:
    kept = kept_segments(10.0, [Segment(8.0, 10.0)], kept_pause=0.2, edge=0.1)

    assert kept[-1].end == pytest.approx(8.1, abs=FRAME_SECONDS)


def test_a_pause_shorter_than_the_breath_is_left_alone() -> None:
    assert len(kept_segments(10.0, [Segment(4.0, 4.1)], kept_pause=0.2)) == 1


def test_the_kept_parts_start_and_end_on_whole_frames() -> None:
    kept = kept_segments(10.0, [Segment(4.013, 6.071)])

    for segment in kept:
        assert segment.start / FRAME_SECONDS == pytest.approx(round(segment.start / FRAME_SECONDS))
        assert segment.end / FRAME_SECONDS == pytest.approx(round(segment.end / FRAME_SECONDS))


@pytest.fixture
def time_map() -> TimeMap:
    """Keeps 0-2 s and 5-9 s, twice as fast: 6 s become 3 s."""
    return TimeMap([Segment(0.0, 2.0), Segment(5.0, 9.0)], speed=2.0)


def test_a_moment_after_a_cut_moves_back_and_speeds_up(time_map: TimeMap) -> None:
    assert time_map.new_time(6.0) == pytest.approx(1.5)


def test_a_moment_inside_a_cut_lands_where_the_cut_joins(time_map: TimeMap) -> None:
    assert time_map.new_time(3.5) == pytest.approx(1.0)


def test_the_new_duration_counts_only_the_kept_parts(time_map: TimeMap) -> None:
    assert time_map.new_duration == pytest.approx(3.0)


def test_words_keep_their_text_with_new_times(time_map: TimeMap) -> None:
    assert remap_words([Word("capivara", 5.0, 6.0)], time_map) == [Word("capivara", 1.0, 1.5)]


def test_caption_blocks_keep_her_creators_corrections(time_map: TimeMap) -> None:
    blocks = [CaptionBlock(5.0, 7.0, "Deixei uma capivara sozinha")]

    assert remap_blocks(blocks, time_map) == [CaptionBlock(1.0, 2.0, "Deixei uma capivara sozinha")]


def test_the_selection_covers_every_kept_part() -> None:
    assert selection_expression([(0.0, 2.0), (5.0, 9.0)]) == (
        "between(t,0.0000,2.0000)+between(t,5.0000,9.0000)"
    )
