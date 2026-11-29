"""Records the creator's narration over a clip.

    python -m studio.narrate D:\\clipes\\reels-2026-11-29-153012.mp4 [--mudo]

A 3-second countdown, then the clip plays in a window while the microphone records. When
it ends: [R]egravar, [O]uvir (the clip with this take), [A]ceitar or [S]air. Every take is
kept in the clip's folder; the accepted one becomes narracao.wav.
"""

import argparse
import sys
import time
from pathlib import Path

from studio.clip_folder import ClipFolder
from studio.ffmpeg_tools import (
    FfmpegPreviewMaker,
    FfplayClipPlayer,
    StudioToolError,
    probe_duration_seconds,
)
from studio.microphone import MicrophoneError, SounddeviceRecorder
from studio.narration_session import NarrationSession, Take
from studio.settings import StudioSettings

MENU = "[R]egravar  [O]uvir  [A]ceitar  [S]air: "


def parse_arguments(arguments: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Grava a sua narração por cima de um clipe.")
    parser.add_argument("clip", type=Path, help="O clipe (.mp4); ele nunca é alterado.")
    parser.add_argument(
        "--mudo",
        action="store_true",
        help="Toca o clipe sem som (sem fone, o som do jogo vazaria no microfone).",
    )
    return parser.parse_args(arguments)


def main(arguments: list[str] | None = None) -> int:
    options = parse_arguments(sys.argv[1:] if arguments is None else arguments)
    if not options.clip.is_file():
        print(f"Clipe não encontrado: {options.clip}")
        return 1
    settings = StudioSettings()
    try:
        session = NarrationSession(
            ClipFolder(options.clip, settings.clips_dir),
            probe_duration_seconds(settings.ffprobe_path, options.clip),
            FfplayClipPlayer(settings.ffplay_path),
            SounddeviceRecorder(),
            FfmpegPreviewMaker(settings.ffmpeg_path),
            wait_one_second=lambda: time.sleep(1),
        )
        return run_menu(session, options.mudo)
    except (StudioToolError, MicrophoneError) as error:
        print(f"Erro: {error}")
        return 1


def run_menu(session: NarrationSession, muted: bool) -> int:
    take = _record(session, muted)
    while True:
        choice = input(MENU).strip().lower()
        if choice == "r":
            take = _record(session, muted)
        elif choice == "o":
            session.preview(take)
        elif choice == "a":
            print(f"Narração aceita: {session.accept(take)}")
            return 0
        elif choice == "s":
            print("Saindo sem aceitar; as tentativas ficam na pasta do clipe.")
            return 0


def _record(session: NarrationSession, muted: bool) -> Take:
    take = session.record_take(muted)
    print(f"Tentativa salva: {take.path.name} (sincronia: {take.playback_offset_seconds:+.3f} s)")
    return take


if __name__ == "__main__":
    sys.exit(main())
