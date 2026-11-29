import re
from pathlib import Path

TAKE_PATTERN = re.compile(r"^narracao-take-(\d+)\.wav$")
NARRATION_FILE_NAME = "narracao.wav"
PREVIEW_FILE_NAME = "previa.mp4"


class ClipFolder:
    """The studio's folder of one clip: clips_dir/<clip name>/. Everything the studio makes
    for the clip goes there; the original video next to it is only read, never changed."""

    def __init__(self, clip_path: Path, clips_dir: Path) -> None:
        self.clip_path = clip_path
        self.path = clips_dir / clip_path.stem

    def create(self) -> None:
        self.path.mkdir(parents=True, exist_ok=True)

    @property
    def narration_path(self) -> Path:
        """The take her creator accepted, already in sync with the clip."""
        return self.path / NARRATION_FILE_NAME

    @property
    def preview_path(self) -> Path:
        return self.path / PREVIEW_FILE_NAME

    def next_take_path(self) -> Path:
        """narracao-take-1.wav, then -2, -3...: a new take never overwrites an old one."""
        return self.path / f"narracao-take-{self._highest_take_number() + 1}.wav"

    def _highest_take_number(self) -> int:
        if not self.path.exists():
            return 0
        numbers = [
            int(match.group(1))
            for file in self.path.iterdir()
            if (match := TAKE_PATTERN.match(file.name)) is not None
        ]
        return max(numbers, default=0)


def resolve_clip_folder(clip_or_folder: Path, clips_dir: Path) -> ClipFolder:
    """The studio folder of a clip, given the clip (D:/clipes/x.mp4) or its folder
    (D:/clipes/x). For a folder, the clip is the .mp4 of the same name next to it, and the
    folder is used where it is, even outside clips_dir."""
    if clip_or_folder.is_dir():
        parent = clip_or_folder.parent
        return ClipFolder(parent / f"{clip_or_folder.name}.mp4", parent)
    return ClipFolder(clip_or_folder, clips_dir)
