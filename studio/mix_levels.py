"""How loud each sound of a Reels take plays in its final video, in percent of its normal
level: her creator's voice, the video's own sound (or the game's) and the music.

They are a balance, not the final loudness: the whole mix is still brought to about
-14 LUFS afterwards. Lowering the music makes the voice stand out more; it does not make
the video quieter.

They live in the clip's folder as mixagem.json, which her creator can edit by hand:

    {"voz": 100, "som_do_video": 100, "musica": 20}
"""

import json
from dataclasses import dataclass
from pathlib import Path

MIX_FILE_NAME = "mixagem.json"
MAX_PERCENT = 200
"""Twice the normal level: louder than that only distorts."""
_VOICE_KEY = "voz"
_SCENE_KEY = "som_do_video"
_MUSIC_KEY = "musica"


class MixLevelsError(Exception):
    """Raised, in Portuguese, when a level is out of range or mixagem.json is unreadable."""


@dataclass(frozen=True)
class MixLevels:
    voice_percent: int = 100
    scene_percent: int = 100
    """The video's own sound, or the game's for a take recorded in the world."""
    music_percent: int = 20
    """A song is mastered much louder than a voice: at 20% it sits under the narration."""

    def __post_init__(self) -> None:
        for name, percent in [
            ("da voz", self.voice_percent),
            ("do som do vídeo", self.scene_percent),
            ("da música", self.music_percent),
        ]:
            if not 0 <= percent <= MAX_PERCENT:
                raise MixLevelsError(f"O volume {name} vai de 0 a {MAX_PERCENT}%: {percent}%.")

    @property
    def voice_gain(self) -> float:
        return self.voice_percent / 100

    @property
    def scene_gain(self) -> float:
        return self.scene_percent / 100

    @property
    def music_gain(self) -> float:
        return self.music_percent / 100


def mix_levels_path(folder_path: Path) -> Path:
    return folder_path / MIX_FILE_NAME


def load_mix_levels(folder_path: Path) -> MixLevels:
    """The levels saved in the clip's folder; the normal ones when there is no file."""
    path = mix_levels_path(folder_path)
    if not path.is_file():
        return MixLevels()
    try:
        saved = json.loads(path.read_text(encoding="utf-8"))
        return MixLevels(
            int(saved.get(_VOICE_KEY, MixLevels.voice_percent)),
            int(saved.get(_SCENE_KEY, MixLevels.scene_percent)),
            int(saved.get(_MUSIC_KEY, MixLevels.music_percent)),
        )
    except (ValueError, TypeError, AttributeError) as error:
        raise MixLevelsError(f"Não consegui ler {path}: {error}") from error


def save_mix_levels(levels: MixLevels, folder_path: Path) -> Path:
    folder_path.mkdir(parents=True, exist_ok=True)
    path = mix_levels_path(folder_path)
    saved = {
        _VOICE_KEY: levels.voice_percent,
        _SCENE_KEY: levels.scene_percent,
        _MUSIC_KEY: levels.music_percent,
    }
    path.write_text(json.dumps(saved, ensure_ascii=False) + "\n", encoding="utf-8")
    return path
