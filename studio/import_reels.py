"""Imports a video recorded outside the world as a Reels take, to caption and post it.

    python -m studio.import_reels D:\\videos\\passeio.mp4 [D:\\videos\\pastas.mp4 ...]
        [--trecho 2 12-18] [--audio D:\\videos\\voz.wav [--audio D:\\videos\\voz2.wav]]
        [--trecho-audio 2 0-9] [--musica D:\\musicas\\trilha.mp3]
        [--musica-de 30] [--musica-ate 52] [--musica-em 3]
        [--volume-voz 100] [--volume-video 100] [--volume-musica 20]

Several videos play one after the other, in the order given. --trecho VIDEO DE-ATE keeps
only a piece of one of them (counted from 1), in seconds: "12-18", "12-" (to the end) or
"-18" (from the start). Without it, the whole video goes in.

With --audio, that audio is the narration (a voice recorded apart, over the video, both
starting together) and the video's own sound plays under it. --audio again joins another
recording after it (a narration recorded bit by bit), and --trecho-audio AUDIO DE-ATE keeps
a piece of one, like --trecho. Without it, the video's own
sound is the narration. --musica plays a song under it all, from its start or from
--musica-de seconds into it; --musica-ate stops it there (fading out) and --musica-em
brings it in that many seconds into the take. The volumes are percents
of each sound's normal level, saved in the clip's folder as mixagem.json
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
from studio.reels_importing import (
    ImportSources,
    MediaPiece,
    MediaTools,
    ReelsImportError,
    import_take,
)
from studio.settings import StudioSettings

# The last line, for programs that run this one (the world's Reels mode).
IMPORTED_TAKE_PREFIX = "IMPORTED_TAKE="

PieceRange = tuple[float | None, float | None]


def parse_piece_range(text: str) -> PieceRange:
    """'12-18' -> (12, 18); '12-' -> (12, None); '-18' -> (None, 18). A comma works as the
    decimal point too: '2,5-4'."""
    start_text, separator, end_text = text.partition("-")
    if not separator:
        raise ValueError(f"Trecho sem '-': {text} (use DE-ATE, como 12-18).")
    return _optional_seconds(start_text), _optional_seconds(end_text)


def _optional_seconds(text: str) -> float | None:
    stripped = text.strip().replace(",", ".")
    if not stripped:
        return None
    try:
        return float(stripped)
    except ValueError as error:
        raise ValueError(
            f"Não entendi o tempo {text!r} (use segundos, como 12 ou 12,5)."
        ) from error


def video_pieces(video_paths: list[Path], ranges: list[list[str]]) -> tuple[MediaPiece, ...]:
    """The videos as pieces, each cut by its --trecho (VIDEO is counted from 1)."""
    return _pieces(video_paths, ranges, "--trecho", "o vídeo")


def voice_pieces(voice_paths: list[Path], ranges: list[list[str]]) -> tuple[MediaPiece, ...]:
    """The narration's recordings as pieces, each cut by its --trecho-audio."""
    return _pieces(voice_paths, ranges, "--trecho-audio", "o áudio")


def _pieces(
    paths: list[Path], ranges: list[list[str]], flag: str, what: str
) -> tuple[MediaPiece, ...]:
    cut_by_number: dict[int, PieceRange] = {}
    for number_text, range_text in ranges:
        number = int(number_text) if number_text.isdigit() else 0
        if not 1 <= number <= len(paths):
            raise ValueError(f"{flag} {number_text}: não existe {what} {number_text}.")
        cut_by_number[number] = parse_piece_range(range_text)
    return tuple(
        MediaPiece(path, *cut_by_number.get(number, (None, None)))
        for number, path in enumerate(paths, start=1)
    )


def parse_arguments(arguments: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Importa um vídeo como take do Reels.")
    parser.add_argument(
        "videos",
        type=Path,
        nargs="+",
        help="Os vídeos gravados (mp4, mov...), na ordem em que tocam, emendados.",
    )
    parser.add_argument(
        "--trecho",
        nargs=2,
        action="append",
        default=[],
        metavar=("VIDEO", "DE-ATE"),
        help="Usa só um trecho de um vídeo, em segundos: --trecho 2 12-18 (12-, -18).",
    )
    parser.add_argument(
        "--audio",
        type=Path,
        action="append",
        default=[],
        help="Um áudio gravado à parte, com a sua voz (padrão: o som do próprio vídeo). "
        "Repita para emendar outra gravação depois.",
    )
    parser.add_argument(
        "--trecho-audio",
        nargs=2,
        action="append",
        default=[],
        metavar=("AUDIO", "DE-ATE"),
        help="Usa só um trecho de um áudio, em segundos: --trecho-audio 2 0-9.",
    )
    parser.add_argument(
        "--musica", type=Path, default=None, help="Uma música para tocar por baixo de tudo."
    )
    parser.add_argument(
        "--musica-de",
        type=float,
        default=0.0,
        metavar="SEGUNDOS",
        help="De que ponto da música ela começa a tocar (padrão: do começo).",
    )
    parser.add_argument(
        "--musica-ate",
        type=float,
        default=None,
        metavar="SEGUNDOS",
        help="Em que ponto da música ela para, sumindo aos poucos (padrão: toca até o fim).",
    )
    parser.add_argument(
        "--musica-em",
        type=float,
        default=0.0,
        metavar="SEGUNDOS",
        help="Em que segundo do vídeo a música entra (padrão: logo no começo).",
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


def sources_of(options: argparse.Namespace) -> ImportSources:
    """The files chosen in the terminal, with each video's piece. Raises ValueError for a
    badly written --trecho."""
    return ImportSources(
        video_pieces(options.videos, options.trecho),
        voice_pieces(options.audio, options.trecho_audio),
        options.musica,
        options.musica_de,
        options.musica_ate,
        options.musica_em,
    )


def levels_of(options: argparse.Namespace) -> MixLevels:
    return MixLevels(options.volume_voz, options.volume_video, options.volume_musica)


def main(arguments: list[str] | None = None) -> int:
    options = parse_arguments(sys.argv[1:] if arguments is None else arguments)
    settings = StudioSettings()
    print("Importando (imagem em 1080x1920 e o som separado em partes)...")
    try:
        levels = levels_of(options)
        take = import_take(
            sources_of(options),
            settings.clips_dir,
            datetime.now(),
            MediaTools(settings.ffmpeg_path, settings.ffprobe_path),
            SubprocessRunner(),
            levels,
        )
    except (ReelsImportError, MixLevelsError, StudioToolError, ValueError) as error:
        print(f"Erro: {error}")
        return 1
    print(f"Take: {take.mixed_path}")
    print(f"Para legendar: python -m studio.edit_reels {take.mixed_path}")
    print(f"{IMPORTED_TAKE_PREFIX}{take.mixed_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
