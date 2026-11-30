"""Cuts the start and the end of an edited Reels video.

    python -m studio.trim_reels D:\\clipes\\reels-2026-11-29-153012 --inicio 0.3 --fim 0.5

Takes --inicio seconds from the start and --fim seconds from the end of the clip folder's
final.mp4 (captions and sound together). The uncut video stays as final-completo.mp4, and
every cut starts from it. The world's review screen runs this before posting.
"""

import argparse
import sys
from pathlib import Path

from studio.edit_reels import FINAL_VIDEO_PREFIX
from studio.ffmpeg_tools import StudioToolError, SubprocessRunner, probe_duration_seconds
from studio.reels_trimming import TrimmingError, trim_final_video
from studio.settings import StudioSettings


def parse_arguments(arguments: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Corta o começo e o fim de um vídeo do Reels.")
    parser.add_argument("pasta", type=Path, help="A pasta do clipe (com o final.mp4).")
    parser.add_argument("--inicio", type=float, default=0.0, metavar="SEGUNDOS")
    parser.add_argument("--fim", type=float, default=0.0, metavar="SEGUNDOS")
    return parser.parse_args(arguments)


def main(arguments: list[str] | None = None) -> int:
    options = parse_arguments(sys.argv[1:] if arguments is None else arguments)
    settings = StudioSettings()
    try:
        final_path = trim_final_video(
            options.pasta,
            options.inicio,
            options.fim,
            lambda video_path: probe_duration_seconds(settings.ffprobe_path, video_path),
            settings.ffmpeg_path,
            SubprocessRunner(),
        )
    except (TrimmingError, StudioToolError) as error:
        print(f"Erro: {error}")
        return 1
    print(f"Cortado: {options.inicio:.2f} s do começo e {options.fim:.2f} s do fim.")
    print(f"{FINAL_VIDEO_PREFIX}{final_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
