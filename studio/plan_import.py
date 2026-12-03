"""Measures an import before it is made: how long each video piece is, how long the
narration is and how many seconds of video it still needs. Nothing is written.

    python -m studio.plan_import D:\\videos\\passeio.mp4 --audio D:\\videos\\voz.m4a

Takes the same options as studio.import_reels. The last line, for the world's import
panel, is IMPORT_PLAN= followed by the measures in JSON:

    {"pieces": [27.6], "video_seconds": 27.6, "narration_seconds": 34.0,
     "missing_video_seconds": 6.4}

narration_seconds is null when the video's own sound is the narration. music_seconds is
the whole song's length, null when there is no music.
"""

import json
import sys

from studio.ffmpeg_tools import StudioToolError, SubprocessRunner
from studio.import_reels import parse_arguments, sources_of
from studio.reels_importing import ImportPlan, MediaTools, ReelsImportError, plan_import
from studio.settings import StudioSettings

IMPORT_PLAN_PREFIX = "IMPORT_PLAN="


def plan_summary(plan: ImportPlan) -> dict[str, object]:
    """The plan in plain numbers, rounded to milliseconds."""
    narration = plan.narration_seconds
    return {
        "pieces": [round(cut.seconds, 3) for cut in plan.cuts],
        "video_seconds": round(plan.video_seconds, 3),
        "narration_seconds": None if narration is None else round(narration, 3),
        "missing_video_seconds": round(plan.missing_video_seconds, 3),
        "music_seconds": None if plan.music_seconds is None else round(plan.music_seconds, 3),
    }


def main(arguments: list[str] | None = None) -> int:
    options = parse_arguments(sys.argv[1:] if arguments is None else arguments)
    settings = StudioSettings()
    try:
        plan = plan_import(
            sources_of(options),
            MediaTools(settings.ffmpeg_path, settings.ffprobe_path),
            SubprocessRunner(),
        )
    except (ReelsImportError, StudioToolError, ValueError) as error:
        print(f"Erro: {error}")
        return 1
    print(f"{IMPORT_PLAN_PREFIX}{json.dumps(plan_summary(plan))}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
