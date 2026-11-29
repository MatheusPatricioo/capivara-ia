"""Exports a clip ready for TikTok and Instagram Reels.

    python -m studio.finalize D:\\clipes\\reels-2026-11-29-153012.mp4 [--capa-em 3.5]

Needs narracao.wav (studio.narrate) and legenda.srt (studio.subtitle, reviewed). Makes
final.mp4 (1080x1920, 30 FPS, H.264 + AAC, the voice at about -14 LUFS, captions burned in)
and capa.jpg, then checks a few frames in verificacao/.
"""

import argparse
import sys
from pathlib import Path

from studio.caption_check import CaptionCheck, check_captions
from studio.clip_folder import resolve_clip_folder
from studio.ffmpeg_tools import StudioToolError, SubprocessRunner, probe_duration_seconds
from studio.finalizing import ExportTools, FinalizingError, finalize_clip
from studio.loudness import LoudnessError
from studio.safe_area import CAPTION_SAFE_AREA
from studio.settings import PROJECT_ROOT, StudioSettings

FONTS_DIR = PROJECT_ROOT / "studio" / "fonts"


def parse_arguments(arguments: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Finaliza o clipe para TikTok e Reels.")
    parser.add_argument("clip", type=Path, help="O clipe (.mp4) ou a pasta dele no estúdio.")
    parser.add_argument(
        "--capa-em",
        type=float,
        default=None,
        metavar="SEGUNDOS",
        help="O segundo do clipe usado na capa (padrão: o meio).",
    )
    return parser.parse_args(arguments)


def main(arguments: list[str] | None = None) -> int:
    options = parse_arguments(sys.argv[1:] if arguments is None else arguments)
    settings = StudioSettings()
    folder = resolve_clip_folder(options.clip, settings.clips_dir)
    if not folder.clip_path.is_file():
        print(f"Clipe não encontrado: {folder.clip_path}")
        return 1
    tools = ExportTools(settings.ffmpeg_path, settings.ffprobe_path, FONTS_DIR)
    runner = SubprocessRunner()
    try:
        clip_seconds = probe_duration_seconds(settings.ffprobe_path, folder.clip_path)
        print("Finalizando (narração, volume, legenda e capa)...")
        finalized = finalize_clip(folder, clip_seconds, tools, runner, options.capa_em)
        checks = check_captions(
            folder.path, finalized.video_path, finalized.captions, tools, runner
        )
    except (FinalizingError, StudioToolError, LoudnessError) as error:
        print(f"Erro: {error}")
        return 1
    print(f"Vídeo: {finalized.video_path}")
    print(f"Capa:  {finalized.cover_path}")
    voice_lufs = f"{finalized.voice_lufs_before:.1f}"
    print(f"Volume: voz gravada {voice_lufs} LUFS → vídeo final {finalized.final_lufs:.1f} LUFS")
    _print_checks(checks)
    return 0 if all(check.passed for check in checks) else 2


def _print_checks(checks: list[CaptionCheck]) -> None:
    area = CAPTION_SAFE_AREA
    print(f"\nLegenda na área livre (x {area.left}–{area.right}, y {area.top}–{area.bottom}):")
    for check in checks:
        box = check.caption_box
        where = f"x {box.left}–{box.right}, y {box.top}–{box.bottom}" if box else "nenhuma legenda"
        verdict = "ok" if check.passed else "FORA DA ÁREA OU PEQUENA"
        moment = f"{check.at_seconds:6.2f}s"
        print(f"  {moment}  {verdict:<24} {where}  “{check.text}”  {check.frame_path.name}")


if __name__ == "__main__":
    sys.exit(main())
