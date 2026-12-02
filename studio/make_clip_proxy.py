"""Makes what the world's trimmer needs from a video: a light copy to play and a strip of
frames, kept in the system's temporary folder and made again only when the video changes.

    python -m studio.make_clip_proxy D:\\videos\\pastas.mp4

The last lines, for the world, are CLIP_PROXY=<the .ogv>, CLIP_FILMSTRIP=<the .png> and
CLIP_SECONDS=<the video's length>.
"""

import argparse
import sys
import tempfile
from pathlib import Path

from studio.clip_proxy import make_clip_proxy
from studio.ffmpeg_tools import StudioToolError, SubprocessRunner
from studio.reels_importing import MediaTools, ReelsImportError
from studio.settings import StudioSettings

PROXY_PREFIX = "CLIP_PROXY="
FILMSTRIP_PREFIX = "CLIP_FILMSTRIP="
SECONDS_PREFIX = "CLIP_SECONDS="
CACHE_DIR_NAME = "capivara-cortador"


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Prepara um vídeo para o cortador do Reels.")
    parser.add_argument("video", type=Path, help="O vídeo (mp4, mov...).")
    options = parser.parse_args(sys.argv[1:] if arguments is None else arguments)
    settings = StudioSettings()
    try:
        proxy = make_clip_proxy(
            options.video,
            Path(tempfile.gettempdir()) / CACHE_DIR_NAME,
            MediaTools(settings.ffmpeg_path, settings.ffprobe_path),
            SubprocessRunner(),
        )
    except (ReelsImportError, StudioToolError) as error:
        print(f"Erro: {error}")
        return 1
    print(f"{PROXY_PREFIX}{proxy.proxy_path}")
    print(f"{FILMSTRIP_PREFIX}{proxy.filmstrip_path}")
    print(f"{SECONDS_PREFIX}{proxy.seconds:.3f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
