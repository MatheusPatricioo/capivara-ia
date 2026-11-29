"""Transcribes the accepted narration into captions to review before the export.

    python -m studio.subtitle D:\\clipes\\reels-2026-11-29-153012.mp4 [--refazer]

The clip's folder (or the clip itself) gets palavras.json (every word with its time) and
legenda.srt (blocks of 2 to 4 words). Edit legenda.srt freely: the export reads it.
"""

import argparse
import sys
from pathlib import Path

from studio.captioning import CaptioningError, captions_path, ensure_can_write, write_captions
from studio.clip_folder import resolve_clip_folder
from studio.settings import StudioSettings
from studio.word_transcriber import FasterWhisperWordTranscriber, TranscriptionError


def parse_arguments(arguments: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Gera a legenda da narração aceita.")
    parser.add_argument("clip", type=Path, help="O clipe (.mp4) ou a pasta dele no estúdio.")
    parser.add_argument(
        "--refazer",
        action="store_true",
        help="Gera de novo mesmo que legenda.srt exista (as suas correções se perdem).",
    )
    return parser.parse_args(arguments)


def main(arguments: list[str] | None = None) -> int:
    options = parse_arguments(sys.argv[1:] if arguments is None else arguments)
    settings = StudioSettings()
    folder = resolve_clip_folder(options.clip, settings.clips_dir)
    try:
        ensure_can_write(folder.path, folder.narration_path, options.refazer)
        print(f"Transcrevendo com o Whisper {settings.whisper_model}...")
        transcriber = FasterWhisperWordTranscriber.load(
            settings.whisper_model,
            settings.whisper_language,
            settings.whisper_device,
            settings.whisper_compute_type,
        )
        blocks = write_captions(
            folder.path, folder.narration_path, transcriber, overwrite=options.refazer
        )
    except (CaptioningError, TranscriptionError) as error:
        print(f"Erro: {error}")
        return 1
    for block in blocks:
        print(f"  {block.start:6.2f}s  {block.text}")
    print(f"\nRevise e corrija em {captions_path(folder.path)} antes de finalizar.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
