"""Tightens a narrated Reels take before it is edited: the long pauses between lines are
cut down and the whole take plays a little faster, so the video gets shorter (long Reels
lose viewers). The picture, the voice and the game sound are cut at the same moments.

The take's captions are kept, with the times moved to the tightened take, so the words
her creator corrected on the review screen are not lost (Whisper does not run again).
The result is a new take next to the old one, reels-<moment>-curto.mp4, with its parts.
"""

import re
import shutil
from dataclasses import dataclass
from pathlib import Path

from studio import export_commands
from studio.captioning import captions_path, words_path
from studio.captions import CaptionBlock, Word, format_srt, load_words, parse_srt, save_words
from studio.clip_folder import ClipFolder
from studio.finalizing import ToolRunner
from studio.mix_levels import mix_levels_path
from studio.reels_take import ReelsTake

TIGHT_SUFFIX = "-curto"
FRAME_SECONDS = 1 / 30
DEFAULT_SPEED = 1.1
"""10% faster: the voice keeps its pitch (atempo) and still sounds natural."""
KEPT_PAUSE_SECONDS = 0.25
"""What is left of each long pause: a breath between lines."""
EDGE_SECONDS = 0.15
"""Silence kept before the first word and after the last one."""
SILENCE_THRESHOLD_DB = -50
MIN_PAUSE_SECONDS = 0.4
_SILENCE_START = re.compile(r"silence_start: (-?[\d.]+)")
_SILENCE_END = re.compile(r"silence_end: (-?[\d.]+)")


class TighteningError(Exception):
    """Raised, in Portuguese, when the take cannot be tightened."""


@dataclass(frozen=True)
class Segment:
    start: float
    end: float

    @property
    def seconds(self) -> float:
        return self.end - self.start


def parse_silences(ffmpeg_output: str, duration: float) -> list[Segment]:
    """The silences ffmpeg's silencedetect printed. One still open at the end of the
    audio closes at its duration."""
    starts = [float(found) for found in _SILENCE_START.findall(ffmpeg_output)]
    ends = [float(found) for found in _SILENCE_END.findall(ffmpeg_output)]
    ends += [duration] * (len(starts) - len(ends))
    return [
        Segment(max(start, 0.0), min(end, duration))
        for start, end in zip(starts, ends, strict=True)
    ]


def kept_segments(
    duration: float,
    silences: list[Segment],
    kept_pause: float = KEPT_PAUSE_SECONDS,
    edge: float = EDGE_SECONDS,
) -> list[Segment]:
    """The parts of the take that stay, on whole frames so picture and sound stay in sync.
    A pause keeps kept_pause (half on each side); the take's very start and end keep edge."""
    cuts: list[Segment] = []
    for silence in silences:
        is_start = silence.start <= FRAME_SECONDS
        is_end = silence.end >= duration - FRAME_SECONDS
        cut_start = silence.start if is_start else silence.start + kept_pause / 2
        cut_end = silence.end if is_end else silence.end - kept_pause / 2
        if is_start:
            cut_end = silence.end - edge
        if is_end:
            cut_start = silence.start + edge
        if cut_end - cut_start >= FRAME_SECONDS:
            cuts.append(Segment(cut_start, cut_end))
    kept: list[Segment] = []
    position = 0.0
    for cut in sorted(cuts, key=lambda segment: segment.start):
        kept.append(Segment(position, cut.start))
        position = cut.end
    kept.append(Segment(position, duration))
    snapped = [Segment(_on_frame(segment.start), _on_frame(segment.end)) for segment in kept]
    return [segment for segment in snapped if segment.seconds >= FRAME_SECONDS]


@dataclass(frozen=True)
class TimeMap:
    """Where a moment of the original take lands in the tightened one."""

    segments: list[Segment]
    speed: float

    def new_time(self, original: float) -> float:
        """A moment inside a cut pause lands where the cut joins the two sides."""
        elapsed = 0.0
        for segment in self.segments:
            if original < segment.start:
                break
            if original <= segment.end:
                return (elapsed + original - segment.start) / self.speed
            elapsed += segment.seconds
        return elapsed / self.speed

    @property
    def new_duration(self) -> float:
        return sum(segment.seconds for segment in self.segments) / self.speed


def remap_words(words: list[Word], time_map: TimeMap) -> list[Word]:
    return [
        Word(word.text, time_map.new_time(word.start), time_map.new_time(word.end))
        for word in words
    ]


def remap_blocks(blocks: list[CaptionBlock], time_map: TimeMap) -> list[CaptionBlock]:
    return [
        CaptionBlock(time_map.new_time(block.start), time_map.new_time(block.end), block.text)
        for block in blocks
    ]


def tight_path(mixed_path: Path) -> Path:
    return mixed_path.with_name(mixed_path.stem + TIGHT_SUFFIX + mixed_path.suffix)


def tighten_take(
    take: ReelsTake,
    clips_dir: Path,
    duration: float,
    ffmpeg_path: str,
    runner: ToolRunner,
    speed: float = DEFAULT_SPEED,
) -> tuple[Path, TimeMap]:
    """Writes the tightened take (its parts and its captions' folder) and returns its MP4."""
    if take.mixed_path.stem.endswith(TIGHT_SUFFIX):
        raise TighteningError("Este take já foi encurtado: use o take original.")
    detection = runner.run(
        export_commands.detect_silences(
            ffmpeg_path, take.voice_path, SILENCE_THRESHOLD_DB, MIN_PAUSE_SECONDS
        )
    )
    segments = kept_segments(duration, parse_silences(detection.stderr, duration))
    time_map = TimeMap(segments, speed)
    output_path = tight_path(take.mixed_path)
    tight = ReelsTake.parts_for(
        output_path,
        has_game_audio=take.game_audio_path is not None,
        has_music=take.music_path is not None,
    )
    expression = export_commands.selection_expression(
        [(segment.start, segment.end) for segment in segments]
    )
    runner.run(
        export_commands.tighten_video(
            ffmpeg_path, take.video_path, tight.video_path, expression, speed
        )
    )
    runner.run(
        export_commands.tighten_audio(
            ffmpeg_path, take.voice_path, tight.voice_path, expression, speed
        )
    )
    if take.game_audio_path is not None and tight.game_audio_path is not None:
        runner.run(
            export_commands.tighten_audio(
                ffmpeg_path, take.game_audio_path, tight.game_audio_path, expression, speed
            )
        )
    # The music is not a recording of the take: it plays from its start, at its own pace,
    # under the shorter take too.
    if take.music_path is not None and tight.music_path is not None:
        shutil.copyfile(take.music_path, tight.music_path)
    runner.run(
        export_commands.mux_scene(ffmpeg_path, tight.video_path, tight.voice_path, output_path)
    )
    original_folder = ClipFolder(take.mixed_path, clips_dir)
    tightened_folder = ClipFolder(output_path, clips_dir)
    _carry_mix_levels(original_folder, tightened_folder)
    _carry_captions(original_folder, tightened_folder, time_map)
    return output_path, time_map


def _carry_mix_levels(original: ClipFolder, tightened: ClipFolder) -> None:
    levels_path = mix_levels_path(original.path)
    if levels_path.is_file():
        tightened.create()
        shutil.copyfile(levels_path, mix_levels_path(tightened.path))


def _carry_captions(original: ClipFolder, tightened: ClipFolder, time_map: TimeMap) -> None:
    """The corrected legenda.srt and the heard words, moved to the new times. Without them
    the studio simply transcribes the tightened take."""
    tightened.create()
    srt_path = captions_path(original.path)
    if srt_path.is_file():
        blocks = parse_srt(srt_path.read_text(encoding="utf-8"))
        captions_path(tightened.path).write_text(
            format_srt(remap_blocks(blocks, time_map)), encoding="utf-8"
        )
    heard_path = words_path(original.path)
    if heard_path.is_file():
        save_words(remap_words(load_words(heard_path), time_map), words_path(tightened.path))
    elif tightened.path.exists() and not any(tightened.path.iterdir()):
        shutil.rmtree(tightened.path)


def _on_frame(seconds: float) -> float:
    return round(seconds / FRAME_SECONDS) * FRAME_SECONDS
