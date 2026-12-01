"""Imports a video recorded outside the world as a Reels take, to caption and post it.

    python -m studio.import_reels D:\\videos\\passeio.mp4 [--audio D:\\videos\\voz.wav]
        [--musica D:\\musicas\\trilha.mp3] [--volume-voz 100] [--volume-video 100]
        [--volume-musica 20]

With --audio, that audio is the narration (a voice recorded apart, over the video, both
starting together) and the video's own sound plays under it. Without it, the video's own
sound is the narration. --musica plays a song under it all, from its start. The volumes
are percents of each sound's normal level, saved in the clip's folder as mixagem.json
(edit it and run edit_reels again to remix). The take is written in the clips folder;
then edit it as any take:

    python -m studio.edit_reels D:\\clipes\\reels-2026-12-01-101500.mp4
"""

import argparse
import sys
from datetime import datetime
from pathlib import Path

from studio.ffmpeg_tools import StudioToolError, SubprocessRunner
from studio.mix_levels import MAX_PERCENT, MixLevels, MixLevelsError
from studio.reels_importing import ImportSources, MediaTools, ReelsImportError, import_take
from studio.settings import StudioSettings

# The last line, for programs that run this one (the world's Reels mode).
IMPORTED_TAKE_PREFIX = "IMPORTED_TAKE="


def parse_arguments(arguments: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Importa um vídeo como take do Reels.")
    parser.add_argument("video", type=Path, help="O vídeo gravado (mp4, mov...).")
    parser.add_argument(
        "--audio",
        type=Path,
        default=None,
        help="Um áudio gravado à parte, com a sua voz (padrão: o som do próprio vídeo).",
    )
    parser.add_argument(
        "--musica", type=Path, default=None, help="Uma música para tocar por baixo de tudo."
    )
    default = MixLevels()
    for flag, percent, what in [
        ("--volume-voz", default.voice_percent, "da voz"),
        ("--volume-video", default.scene_percent, "do som do próprio vídeo"),
        ("--volume-musica", default.music_percent, "da música"),
    ]:
        parser.add_argument(
            flag,
            type=int,
            default=percent,
            metavar="PORCENTO",
            help=f"O volume {what}, de 0 a {MAX_PERCENT} (padrão: {percent}).",
        )
    return parser.parse_args(arguments)


def main(arguments: list[str] | None = None) -> int:
    options = parse_arguments(sys.argv[1:] if arguments is None else arguments)
    settings = StudioSettings()
    print("Importando (imagem em 1080x1920 e o som separado em partes)...")
    try:
        levels = MixLevels(options.volume_voz, options.volume_video, options.volume_musica)
        take = import_take(
            ImportSources(options.video, options.audio, options.musica),
            settings.clips_dir,
            datetime.now(),
            MediaTools(settings.ffmpeg_path, settings.ffprobe_path),
            SubprocessRunner(),
            levels,
        )
    except (ReelsImportError, MixLevelsError, StudioToolError) as error:
        print(f"Erro: {error}")
        return 1
    print(f"Take: {take.mixed_path}")
    print(f"Para legendar: python -m studio.edit_reels {take.mixed_path}")
    print(f"{IMPORTED_TAKE_PREFIX}{take.mixed_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
