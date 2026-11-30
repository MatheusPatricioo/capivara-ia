"""The ffmpeg command lines of the export, built as lists so they can be tested as data."""

from pathlib import Path

from studio.loudness import measuring_filter, measuring_leveled_voice_filter
from studio.safe_area import FRAME_HEIGHT, FRAME_WIDTH

FPS = 30
AUDIO_SAMPLE_RATE = 48000
# The game under the voice: a bit lower all the time, and much lower while she is narrated.
GAME_VOLUME_DB = -6
DUCKING = "sidechaincompress=threshold=0.03:ratio=8:attack=15:release=350"
# About -1.5 dBFS: the final mix never clips. level=disabled, because by default alimiter
# raises the output back to full scale, which would undo the loudness target.
LIMITER = "alimiter=limit=0.84:level=disabled"
FIT_TO_FRAME = (
    f"scale={FRAME_WIDTH}:{FRAME_HEIGHT}:force_original_aspect_ratio=decrease,"
    f"pad={FRAME_WIDTH}:{FRAME_HEIGHT}:(ow-iw)/2:(oh-ih)/2:color=black,setsar=1"
)
ASS_FILE_NAME = "legenda.ass"


REVIEW_VIDEO_WIDTH = 540


def filter_path(path: Path) -> str:
    """A path inside a filter option: forward slashes, quoted, and the colon of "D:"
    escaped, because ffmpeg reads a bare colon as the start of the next option."""
    return "'" + path.as_posix().replace(":", "\\:") + "'"


def mux_scene(
    ffmpeg_path: str, video_path: Path, game_audio_path: Path, output_path: Path
) -> list[str]:
    """The picture of a Reels take with only the game sound: the scene the narration goes
    over. The picture is copied as it is; the sound becomes AAC."""
    return [
        ffmpeg_path, "-y", "-v", "error",
        "-i", str(video_path), "-i", str(game_audio_path),
        "-map", "0:v", "-map", "1:a",
        "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
        "-shortest", "-movflags", "+faststart",
        str(output_path),
    ]  # fmt: skip


def render_review_video(ffmpeg_path: str, video_path: Path, output_path: Path) -> list[str]:
    """A light Ogg Theora copy of the final video, the only format Godot plays, for the
    review screen in the world. The post itself is always the MP4."""
    return [
        ffmpeg_path,
        "-y",
        "-v",
        "error",
        "-i",
        str(video_path),
        "-vf",
        f"scale={REVIEW_VIDEO_WIDTH}:-2",
        "-c:v",
        "libtheora",
        "-q:v",
        "7",
        "-c:a",
        "libvorbis",
        "-q:a",
        "4",
        str(output_path),
    ]


def trim_video(
    ffmpeg_path: str, video_path: Path, output_path: Path, start_seconds: float, kept_seconds: float
) -> list[str]:
    """Keeps kept_seconds from start_seconds on. Encoded again (not copied), so the cut
    lands on the exact frame instead of the nearest keyframe."""
    return [
        ffmpeg_path, "-y", "-v", "error",
        "-ss", f"{start_seconds:.3f}", "-i", str(video_path), "-t", f"{kept_seconds:.3f}",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "192k", "-ar", str(AUDIO_SAMPLE_RATE),
        "-movflags", "+faststart", str(output_path),
    ]  # fmt: skip


def measure_loudness(ffmpeg_path: str, audio_path: Path) -> list[str]:
    return [
        ffmpeg_path, "-hide_banner", "-nostats",
        "-i", str(audio_path),
        "-af", measuring_filter(),
        "-f", "null", "-",
    ]  # fmt: skip


def measure_leveled_voice(ffmpeg_path: str, narration_path: Path) -> list[str]:
    """The voice's loudness after leveling, the way the final video will have it."""
    return [
        ffmpeg_path, "-hide_banner", "-nostats",
        "-i", str(narration_path),
        "-af", measuring_leveled_voice_filter(),
        "-f", "null", "-",
    ]  # fmt: skip


def has_audio_stream(ffprobe_path: str, video_path: Path) -> list[str]:
    return [
        ffprobe_path, "-v", "error",
        "-select_streams", "a",
        "-show_entries", "stream=index",
        "-of", "csv=p=0",
        str(video_path),
    ]  # fmt: skip


def measure_mix(
    ffmpeg_path: str,
    clip_path: Path,
    narration_path: Path,
    voice_filter: str,
    clip_has_audio: bool,
) -> list[str]:
    """Measures the final mix (the voice with the ducked game), sound only: the game adds
    to the voice, so the loudness target is applied to the mix, not to the voice alone."""
    graph = _audio_graph(voice_filter, clip_has_audio, mix_tail=measuring_filter())
    return [
        ffmpeg_path, "-hide_banner", "-nostats",
        "-i", str(clip_path), "-i", str(narration_path),
        "-filter_complex", ";".join(graph),
        "-map", "[audio]", "-f", "null", "-",
    ]  # fmt: skip


def render_final(
    ffmpeg_path: str,
    clip_path: Path,
    narration_path: Path,
    voice_filter: str,
    mix_filter: str,
    clip_has_audio: bool,
    fonts_dir: Path,
    output_path: Path,
) -> list[str]:
    """Runs in the clip's folder, so the captions are read as legenda.ass. voice_filter
    evens out the voice before the mix; mix_filter brings the mix to the target."""
    captions = f"ass={ASS_FILE_NAME}:fontsdir={filter_path(fonts_dir)}"
    video = f"[0:v]{FIT_TO_FRAME},fps={FPS},{captions}[video]"
    mix_tail = f"{mix_filter},aresample={AUDIO_SAMPLE_RATE},{LIMITER}"
    audio = _audio_graph(voice_filter, clip_has_audio, mix_tail)
    return [
        ffmpeg_path, "-y", "-v", "error",
        "-i", str(clip_path), "-i", str(narration_path),
        "-filter_complex", ";".join([video, *audio]),
        "-map", "[video]", "-map", "[audio]",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
        "-r", str(FPS),
        "-c:a", "aac", "-b:a", "192k", "-ar", str(AUDIO_SAMPLE_RATE),
        "-movflags", "+faststart", "-shortest",
        str(output_path),
    ]  # fmt: skip


def _audio_graph(voice_filter: str, clip_has_audio: bool, mix_tail: str) -> list[str]:
    """The voice, and the game ducked under it when the clip has sound; mix_tail runs on
    the result. loudnorm works at 192 kHz inside, so the voice goes back to 48 kHz after it."""
    voice = f"[1:a]{voice_filter},aresample={AUDIO_SAMPLE_RATE},aformat=channel_layouts=stereo"
    if not clip_has_audio:
        return [f"{voice},{mix_tail}[audio]"]
    return [
        f"{voice},asplit=2[voice][voicekey]",
        f"[0:a]aresample={AUDIO_SAMPLE_RATE},aformat=channel_layouts=stereo,"
        f"volume={GAME_VOLUME_DB}dB[game]",
        f"[game][voicekey]{DUCKING}[ducked]",
        f"[voice][ducked]amix=inputs=2:duration=first:normalize=0,{mix_tail}[audio]",
    ]


def extract_frame(
    ffmpeg_path: str, video_path: Path, at_seconds: float, output_path: Path
) -> list[str]:
    return [
        ffmpeg_path, "-y", "-v", "error",
        "-ss", f"{at_seconds:.3f}", "-i", str(video_path),
        "-frames:v", "1", "-vf", FIT_TO_FRAME, "-q:v", "2",
        str(output_path),
    ]  # fmt: skip


def render_captions_alone(
    ffmpeg_path: str, at_seconds: float, fonts_dir: Path, output_path: Path
) -> list[str]:
    """Only the captions, over black, at one moment: to measure where they are drawn.
    Runs in the clip's folder, like render_final."""
    background = f"color=c=black:s={FRAME_WIDTH}x{FRAME_HEIGHT}:r={FPS}:d={at_seconds + 1:.3f}"
    return [
        ffmpeg_path, "-y", "-v", "error",
        "-f", "lavfi", "-i", background,
        "-vf", f"ass={ASS_FILE_NAME}:fontsdir={filter_path(fonts_dir)}",
        "-ss", f"{at_seconds:.3f}", "-frames:v", "1",
        str(output_path),
    ]  # fmt: skip


def detect_silences(
    ffmpeg_path: str, audio_path: Path, threshold_db: float, min_seconds: float
) -> list[str]:
    """Prints silence_start / silence_end for every stretch quieter than threshold_db."""
    return [
        ffmpeg_path, "-hide_banner", "-nostats",
        "-i", str(audio_path),
        "-af", f"silencedetect=noise={threshold_db}dB:d={min_seconds}",
        "-f", "null", "-",
    ]  # fmt: skip


def selection_expression(segments: list[tuple[float, float]]) -> str:
    """For ffmpeg's select and aselect: true inside any of the segments (in seconds)."""
    return "+".join(f"between(t,{start:.4f},{end:.4f})" for start, end in segments)


def tighten_video(
    ffmpeg_path: str, video_path: Path, output_path: Path, expression: str, speed: float
) -> list[str]:
    """Keeps only the selected frames, joined, then plays them speed times faster at 30 FPS."""
    video_filter = f"select='{expression}',setpts=N/FRAME_RATE/TB,setpts=PTS/{speed},fps=30"
    return [
        ffmpeg_path, "-y", "-v", "error",
        "-i", str(video_path),
        "-vf", video_filter,
        "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p",
        str(output_path),
    ]  # fmt: skip


def tighten_audio(
    ffmpeg_path: str, audio_path: Path, output_path: Path, expression: str, speed: float
) -> list[str]:
    """The same selection for a sound, faster without changing its pitch (atempo)."""
    return [
        ffmpeg_path, "-y", "-v", "error",
        "-i", str(audio_path),
        "-af", f"aselect='{expression}',asetpts=N/SR/TB,atempo={speed}",
        "-c:a", "pcm_s16le",
        str(output_path),
    ]  # fmt: skip
