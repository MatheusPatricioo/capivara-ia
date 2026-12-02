"""Makes what the world's trimmer and timeline need from a video (a light copy to play
and a strip of frames) or, with --som, from a sound (an Ogg copy and its waveform), kept
in the system's temporary folder and made again only when the file changes.

    python -m studio.make_clip_proxy D:\\videos\\pastas.mp4
    python -m studio.make_clip_proxy --som D:\\audios\\voz.m4a

The last lines, for the world, are CLIP_PROXY=<the .ogv or .ogg>, CLIP_FILMSTRIP=<the
frames' or the waveform's .png> and CLIP_SECONDS=<the length>.
"""

import argparse
import sys
import tempfile
from pathlib import Path

from studio.clip_proxy import make_audio_proxy, make_clip_proxy
from studio.ffmpeg_tools import StudioToolError, SubprocessRunner
from studio.reels_importing import MediaTools, ReelsImportError
from studio.settings import StudioSettings

PROXY_PREFIX = "CLIP_PROXY="
FILMSTRIP_PREFIX = "CLIP_FILMSTRIP="
SECONDS_PREFIX = "CLIP_SECONDS="
CACHE_DIR_NAME = "capivara-cortador"


def parse_arguments(arguments: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Prepara um vídeo ou som para o Reels.")
    parser.add_argument("arquivo", type=Path, help="O vídeo (mp4, mov...) ou, com --som, o som.")
    parser.add_argument("--som", action="store_true", help="O arquivo é narração ou música.")
    return parser.parse_args(arguments)


def print_for_the_world(proxy_path: Path, picture_path: Path, seconds: float) -> None:
    print(f"{PROXY_PREFIX}{proxy_path}")
    print(f"{FILMSTRIP_PREFIX}{picture_path}")
    print(f"{SECONDS_PREFIX}{seconds:.3f}")


def main(arguments: list[str] | None = None) -> int:
    options = parse_arguments(sys.argv[1:] if arguments is None else arguments)
    settings = StudioSettings()
    tools = MediaTools(settings.ffmpeg_path, settings.ffprobe_path)
    cache_dir = Path(tempfile.gettempdir()) / CACHE_DIR_NAME
    try:
        if options.som:
            sound = make_audio_proxy(options.arquivo, cache_dir, tools, SubprocessRunner())
            print_for_the_world(sound.proxy_path, sound.waveform_path, sound.seconds)
        else:
            video = make_clip_proxy(options.arquivo, cache_dir, tools, SubprocessRunner())
            print_for_the_world(video.proxy_path, video.filmstrip_path, video.seconds)
    except (ReelsImportError, StudioToolError) as error:
        print(f"Erro: {error}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
