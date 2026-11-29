"""Checking the finished video: a few frames to look at, and where the captions really are.

For each checked moment it saves the frame of final.mp4 and renders the captions alone,
over black, at the same moment: the box around the bright pixels is exactly where libass
drew the words, outline and shadow included, which is compared with the free area.
"""

from dataclasses import dataclass
from pathlib import Path

from PIL import Image

from studio import export_commands
from studio.captions import Word
from studio.finalizing import ExportTools, ToolRunner
from studio.safe_area import CAPTION_SAFE_AREA, Box

CHECK_FOLDER_NAME = "verificacao"
MAX_CHECKED_BLOCKS = 4
# Anything brighter than this over the black background is part of the captions.
BRIGHTNESS_THRESHOLD = 24
# A caption line shorter than this, in pixels, is too small to read on a phone.
MIN_READABLE_HEIGHT = 60


@dataclass(frozen=True)
class CaptionCheck:
    at_seconds: float
    text: str
    frame_path: Path
    caption_box: Box | None

    @property
    def is_inside_free_area(self) -> bool:
        return self.caption_box is not None and CAPTION_SAFE_AREA.contains(self.caption_box)

    @property
    def is_readable(self) -> bool:
        box = self.caption_box
        return box is not None and box.bottom - box.top >= MIN_READABLE_HEIGHT

    @property
    def passed(self) -> bool:
        return self.is_inside_free_area and self.is_readable


def moments_to_check(captions: list[list[Word]]) -> list[tuple[float, str]]:
    """The middle of up to 4 blocks: the longest one (the most likely to wrap and grow out
    of the free area), the first, the last, and then others spread over the video."""
    if not captions:
        return []
    count = min(MAX_CHECKED_BLOCKS, len(captions))
    longest = max(range(len(captions)), key=lambda index: len(_text_of(captions[index])))
    chosen = {longest, 0, len(captions) - 1}
    step = (len(captions) - 1) / max(count - 1, 1)
    for spread_index in (round(index * step) for index in range(count)):
        if len(chosen) >= count:
            break
        chosen.add(spread_index)
    return [
        (
            round((captions[index][0].start + captions[index][-1].end) / 2, 3),
            _text_of(captions[index]),
        )
        for index in sorted(chosen)
    ]


def _text_of(block: list[Word]) -> str:
    return " ".join(word.text for word in block)


def check_captions(
    clip_folder: Path,
    video_path: Path,
    captions: list[list[Word]],
    tools: ExportTools,
    runner: ToolRunner,
) -> list[CaptionCheck]:
    check_folder = clip_folder / CHECK_FOLDER_NAME
    check_folder.mkdir(exist_ok=True)
    checks = []
    for number, (at_seconds, text) in enumerate(moments_to_check(captions), start=1):
        frame_path = check_folder / f"quadro-{number:02d}.png"
        alone_path = check_folder / f"legenda-sozinha-{number:02d}.png"
        runner.run(
            export_commands.extract_frame(tools.ffmpeg_path, video_path, at_seconds, frame_path)
        )
        runner.run(
            export_commands.render_captions_alone(
                tools.ffmpeg_path, at_seconds, tools.fonts_dir, alone_path
            ),
            cwd=clip_folder,
        )
        checks.append(CaptionCheck(at_seconds, text, frame_path, bright_box(alone_path)))
    return checks


def bright_box(png_path: Path) -> Box | None:
    """The box around every pixel brighter than the background, or None for a black image."""
    with Image.open(png_path) as image:
        mask = image.convert("L").point(lambda value: 255 if value > BRIGHTNESS_THRESHOLD else 0)
        found = mask.getbbox()
    if found is None:
        return None
    left, top, right, bottom = found
    return Box(left, top, right, bottom)
