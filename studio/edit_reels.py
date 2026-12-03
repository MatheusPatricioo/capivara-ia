"""Edits a Reels take on its own: captions from her creator's voice and the final video.

    python -m studio.edit_reels D:\\clipes\\reels-2026-11-29-153012.mp4 [--refazer-legenda]

The take needs the parts the world's Reels mode keeps (with the microphone on, P). The
clip's folder (D:\\clipes\\reels-2026-11-29-153012\\) gets legenda.srt, editable: run this
again after editing it and the edit keeps the corrections. final.mp4 has the voice at about
-14 LUFS and TikTok-style captions burned in; conferencia\\ has frames to look at.

--musica, --sem-musica and --volume-voz/--volume-video/--volume-musica change the take's
sound first (the review screen's "Som"); the volumes are kept in mixagem.json. --musica-de,
--musica-ate and --musica-em play only a piece of the song (the new one, or the take's),
coming in later; the whole song is kept, so the piece can be chosen again.
"""

import argparse
import sys
from pathlib import Path

from studio.captioning import CaptioningError, WordTranscriber, captions_path
from studio.clip_folder import ClipFolder
from studio.ffmpeg_tools import StudioToolError, SubprocessRunner, probe_duration_seconds
from studio.finalize import FONTS_DIR, print_checks
from studio.finalizing import ExportTools, FinalizingError
from studio.loudness import LoudnessError
from studio.mix_levels import MixLevelsError
from studio.reels_editing import edit_reels_take
from studio.reels_importing import MediaTools, ReelsImportError
from studio.reels_take import ReelsTake, ReelsTakeError
from studio.settings import StudioSettings
from studio.take_sound import MusicCut, SoundChange, change_sound
from studio.word_transcriber import FasterWhisperWordTranscriber, TranscriptionError

EXIT_CHECK_FAILED = 2
# The last line, for programs that run this one (the world's Reels mode): plain ASCII,
# easy to find among the messages for people.
FINAL_VIDEO_PREFIX = "FINAL_VIDEO="
REVIEW_VIDEO_PREFIX = "REVIEW_VIDEO="
NARRATION_TEXT_PREFIX = "NARRATION_TEXT="


def parse_arguments(arguments: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Legenda e edita um take do modo Reels.")
    parser.add_argument("take", type=Path, help="O take do Reels (reels-....mp4).")
    parser.add_argument(
        "--refazer-legenda",
        action="store_true",
        help="Transcreve de novo, apagando as correções do legenda.srt.",
    )
    parser.add_argument(
        "--capa-em",
        type=float,
        default=None,
        metavar="SEGUNDOS",
        help="O segundo do clipe usado na capa (padrão: o meio).",
    )
    music = parser.add_mutually_exclusive_group()
    music.add_argument("--musica", type=Path, default=None, help="Põe ou troca a música do take.")
    music.add_argument("--sem-musica", action="store_true", help="Tira a música do take.")
    for flag, help_text in [
        ("--musica-de", "Em que ponto da música ela começa (padrão: do começo)."),
        ("--musica-ate", "Em que ponto da música ela para, sumindo aos poucos (padrão: o fim)."),
        ("--musica-em", "Em que segundo do vídeo a música entra (padrão: logo no começo)."),
    ]:
        parser.add_argument(flag, type=float, default=None, metavar="SEGUNDOS", help=help_text)
    for flag, what in [
        ("--volume-voz", "da voz"),
        ("--volume-video", "do som do vídeo (ou do jogo)"),
        ("--volume-musica", "da música"),
    ]:
        parser.add_argument(
            flag,
            type=int,
            default=None,
            metavar="PORCENTO",
            help=f"O volume {what}, de 0 a 200 (padrão: o que está no mixagem.json).",
        )
    options = parser.parse_args(arguments)
    if options.sem_musica and music_cut_of(options) is not None:
        parser.error("--sem-musica tira a música: não dá para cortar a música junto.")
    return options


def sound_change_of(options: argparse.Namespace) -> SoundChange:
    return SoundChange(
        options.musica,
        options.sem_musica,
        options.volume_voz,
        options.volume_video,
        options.volume_musica,
        music_cut_of(options),
    )


def music_cut_of(options: argparse.Namespace) -> MusicCut | None:
    """The piece of the song asked for, or None when no --musica-de/-ate/-em was given."""
    asked = [options.musica_de, options.musica_ate, options.musica_em]
    if all(seconds is None for seconds in asked):
        return None
    return MusicCut(
        options.musica_de or 0.0,
        options.musica_ate,
        options.musica_em or 0.0,
    )


def main(arguments: list[str] | None = None) -> int:
    options = parse_arguments(sys.argv[1:] if arguments is None else arguments)
    settings = StudioSettings()

    def load_transcriber() -> WordTranscriber:
        print(f"Transcrevendo a sua voz com o Whisper {settings.whisper_model}...")
        return FasterWhisperWordTranscriber.load(
            settings.whisper_model,
            settings.whisper_language,
            settings.whisper_device,
            settings.whisper_compute_type,
        )

    try:
        take = ReelsTake.from_mixed(options.take)
        folder = ClipFolder(take.mixed_path, settings.clips_dir)
        media_tools = MediaTools(settings.ffmpeg_path, settings.ffprobe_path)
        runner = SubprocessRunner()
        take = change_sound(take, folder.path, sound_change_of(options), media_tools, runner)
        clip_seconds = probe_duration_seconds(settings.ffprobe_path, take.video_path)
        print("Editando (cena, legenda, volume e conferência)...")
        edited = edit_reels_take(
            take,
            folder,
            clip_seconds,
            load_transcriber,
            ExportTools(settings.ffmpeg_path, settings.ffprobe_path, FONTS_DIR),
            runner,
            redo_captions=options.refazer_legenda,
            cover_at_seconds=options.capa_em,
        )
    except (
        ReelsTakeError,
        CaptioningError,
        TranscriptionError,
        FinalizingError,
        StudioToolError,
        LoudnessError,
        MixLevelsError,
        ReelsImportError,
    ) as error:
        print(f"Erro: {error}")
        return 1
    captions_note = "nova" if edited.transcribed else "mantida, com as suas correções"
    print(f"Legenda: {captions_path(folder.path)} ({captions_note})")
    print(f"Vídeo:   {edited.finalized.video_path}")
    print(f"Capa:    {edited.finalized.cover_path}")
    voice_lufs = f"{edited.finalized.voice_lufs_before:.1f}"
    final_lufs = f"{edited.finalized.final_lufs:.1f}"
    print(f"Volume:  voz gravada {voice_lufs} LUFS → vídeo final {final_lufs} LUFS")
    print_checks(edited.checks)
    print(f"{REVIEW_VIDEO_PREFIX}{edited.review_video_path}")
    print(f"{NARRATION_TEXT_PREFIX}{edited.narration_text_path}")
    print(f"{FINAL_VIDEO_PREFIX}{edited.finalized.video_path}")
    return 0 if edited.passed else EXIT_CHECK_FAILED


if __name__ == "__main__":
    sys.exit(main())
