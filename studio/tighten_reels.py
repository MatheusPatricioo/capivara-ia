"""Tightens a narrated Reels take: long pauses cut down and the take a little faster.

    python -m studio.tighten_reels D:\\clipes\\reels-2026-11-29-153012.mp4 [--velocidade 1.1]

Writes reels-<moment>-curto.mp4 and its parts next to the take, with the take's corrected
captions moved to the new times. Then edit it as any take:

    python -m studio.edit_reels D:\\clipes\\reels-2026-11-29-153012-curto.mp4
"""

import argparse
import sys
from pathlib import Path

from studio.ffmpeg_tools import StudioToolError, SubprocessRunner, probe_duration_seconds
from studio.reels_take import ReelsTake, ReelsTakeError
from studio.reels_tightening import DEFAULT_SPEED, TighteningError, tighten_take
from studio.settings import StudioSettings

TIGHT_TAKE_PREFIX = "TIGHT_TAKE="
MIN_SPEED = 1.0
MAX_SPEED = 1.3


def parse_arguments(arguments: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Encurta um take do Reels.")
    parser.add_argument("take", type=Path, help="O take gravado (reels-<momento>.mp4).")
    parser.add_argument("--velocidade", type=float, default=DEFAULT_SPEED, metavar="VEZES")
    return parser.parse_args(arguments)


def main(arguments: list[str] | None = None) -> int:
    options = parse_arguments(sys.argv[1:] if arguments is None else arguments)
    if not MIN_SPEED <= options.velocidade <= MAX_SPEED:
        print(f"Erro: a velocidade vai de {MIN_SPEED} a {MAX_SPEED}.")
        return 1
    settings = StudioSettings()
    try:
        take = ReelsTake.from_mixed(options.take)
        duration = probe_duration_seconds(settings.ffprobe_path, take.video_path)
        tight_path, time_map = tighten_take(
            take, settings.clips_dir, duration, settings.ffmpeg_path, SubprocessRunner(),
            options.velocidade,
        )  # fmt: skip
    except (ReelsTakeError, TighteningError, StudioToolError) as error:
        print(f"Erro: {error}")
        return 1
    pieces = len(time_map.segments)
    print(f"Encurtado: {duration:.1f} s → {time_map.new_duration:.1f} s ({pieces} trechos).")
    print(f"{TIGHT_TAKE_PREFIX}{tight_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
