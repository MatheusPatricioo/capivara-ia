"""Makes a quick preview of an import, to hear whether the sounds fit the video before
captioning it. Takes the same options as studio.import_reels:

    python -m studio.preview_import D:\\videos\\passeio.mp4 --audio D:\\videos\\voz.m4a

The preview (no captions, 540x960) is written in the system's temporary folder, replaced
each time. The last line, for the world's import panel, is PREVIEW_VIDEO=<its path>.
"""

import sys
import tempfile
from pathlib import Path

from studio.ffmpeg_tools import StudioToolError, SubprocessRunner
from studio.import_preview import make_import_preview
from studio.import_reels import levels_of, parse_arguments, sources_of
from studio.mix_levels import MixLevelsError
from studio.reels_importing import MediaTools, ReelsImportError
from studio.settings import StudioSettings

PREVIEW_VIDEO_PREFIX = "PREVIEW_VIDEO="
PREVIEW_DIR_NAME = "capivara-previa-importacao"


def main(arguments: list[str] | None = None) -> int:
    options = parse_arguments(sys.argv[1:] if arguments is None else arguments)
    settings = StudioSettings()
    print("Montando a prévia (sem legenda)...")
    try:
        preview_path = make_import_preview(
            sources_of(options),
            Path(tempfile.gettempdir()) / PREVIEW_DIR_NAME,
            MediaTools(settings.ffmpeg_path, settings.ffprobe_path),
            SubprocessRunner(),
            levels_of(options),
        )
    except (ReelsImportError, MixLevelsError, StudioToolError, ValueError) as error:
        print(f"Erro: {error}")
        return 1
    print(f"{PREVIEW_VIDEO_PREFIX}{preview_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
