"""The ffmpeg command lines of the export, built as lists so they can be tested as data."""

from dataclasses import dataclass
from pathlib import Path

from studio.loudness import (
    VOICE_LEVELER,
    measuring_filter,
    measuring_leveled_voice_filter,
)
from studio.mix_levels import MixLevels
from studio.safe_area import FRAME_HEIGHT, FRAME_WIDTH

FPS = 30
AUDIO_SAMPLE_RATE = 48000
# The game under the voice: a bit lower all the time, and much lower while she is narrated.
GAME_VOLUME_DB = -6
DUCKING = "sidechaincompress=threshold=0.03:ratio=8:attack=15:release=350"
# The music does not stop dead at the last frame.
MUSIC_FADE_SECONDS = 2.0
# About -1.5 dBFS: the final mix never clips. level=disabled, because by default alimiter
# raises the output back to full scale, which would undo the loudness target.
LIMITER = "alimiter=limit=0.84:level=disabled"
FIT_TO_FRAME = (
    f"scale={FRAME_WIDTH}:{FRAME_HEIGHT}:force_original_aspect_ratio=decrease,"
    f"pad={FRAME_WIDTH}:{FRAME_HEIGHT}:(ow-iw)/2:(oh-ih)/2:color=black,setsar=1"
)
ASS_FILE_NAME = "legenda.ass"


# An imported video that is not 9:16 goes in whole, centered over a blurred, zoomed copy of
# itself, instead of black bars or cut sides. A vertical phone video simply fills the frame.
def blurred_fill(input_label: str, output_label: str) -> str:
    """The filter graph that fits one video to the frame. Each label is unique per piece,
    so several pieces can be fitted in the same graph."""
    back, front = f"back_{output_label}", f"front_{output_label}"
    blurred, fitted = f"blurred_{output_label}", f"fitted_{output_label}"
    return (
        f"[{input_label}]split=2[{back}][{front}];"
        f"[{back}]scale={FRAME_WIDTH}:{FRAME_HEIGHT}:force_original_aspect_ratio=increase,"
        f"crop={FRAME_WIDTH}:{FRAME_HEIGHT},boxblur=20:2[{blurred}];"
        f"[{front}]scale={FRAME_WIDTH}:{FRAME_HEIGHT}:force_original_aspect_ratio=decrease:"
        f"force_divisible_by=2[{fitted}];"
        f"[{blurred}][{fitted}]overlay=(W-w)/2:(H-h)/2,setsar=1"
        f",fps={FPS},format=yuv420p,setpts=PTS-STARTPTS[{output_label}]"
    )


@dataclass(frozen=True)
class VideoCut:
    """The part of a video that goes into an imported take: `seconds` long, from
    `start_seconds` on."""

    video_path: Path
    start_seconds: float
    seconds: float
    has_sound: bool


def _cut_inputs(cuts: list[VideoCut]) -> list[str]:
    """Each video read only over its cut: -ss and -t before -i seek straight to it."""
    inputs: list[str] = []
    for cut in cuts:
        inputs += [
            "-ss", f"{cut.start_seconds:.3f}", "-t", f"{cut.seconds:.3f}",
            "-i", str(cut.video_path),
        ]  # fmt: skip
    return inputs


def _joined(labels: list[str], is_video: bool, output_label: str) -> str:
    video_count, audio_count = (1, 0) if is_video else (0, 1)
    inputs = "".join(f"[{label}]" for label in labels)
    return f"{inputs}concat=n={len(labels)}:v={video_count}:a={audio_count}[{output_label}]"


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


def probe_duration(ffprobe_path: str, media_path: Path) -> list[str]:
    """Prints only the duration, in seconds."""
    return [
        ffprobe_path, "-v", "error",
        "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1",
        str(media_path),
    ]  # fmt: skip


def import_picture(
    ffmpeg_path: str, cuts: list[VideoCut], output_path: Path, frozen_seconds: float = 0.0
) -> list[str]:
    """The cuts of any videos, one after the other, as the silent picture of a Reels take:
    1080x1920 at 30 FPS, in H.264. frozen_seconds holds the last frame that much longer,
    for a narration longer than the videos."""
    fitted = [
        blurred_fill(f"{index}:v", f"fitted{index}") + ";" + _exact_length(index, cut)
        for index, cut in enumerate(cuts)
    ]
    labels = [f"picture{index}" for index in range(len(cuts))]
    joined = _joined(labels, is_video=True, output_label="joined")
    freeze = (
        f"tpad=stop_mode=clone:stop_duration={frozen_seconds:.3f}" if frozen_seconds else "null"
    )
    graph = ";".join([*fitted, joined, f"[joined]{freeze}[video]"])
    return [
        ffmpeg_path, "-y", "-v", "error",
        *_cut_inputs(cuts),
        "-filter_complex", graph,
        "-map", "[video]", "-an",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-r", str(FPS),
        str(output_path),
    ]  # fmt: skip


def _exact_length(index: int, cut: VideoCut) -> str:
    """One piece's picture exactly as long as its cut, like its sound: a phone video's
    picture often ends a few frames before its container, and without this each join would
    put the picture further behind the sound. Its last frame holds over what is missing."""
    length = f"{cut.seconds:.3f}"
    return (
        f"[fitted{index}]tpad=stop_mode=clone:stop_duration={length},"
        f"trim=duration={length},setpts=PTS-STARTPTS[picture{index}]"
    )


def import_videos_sound(
    ffmpeg_path: str, cuts: list[VideoCut], output_path: Path, seconds: float
) -> list[str]:
    """The sound of the cuts, one after the other, as a WAV exactly `seconds` long. Each
    cut's sound is padded to its own length, and a silent video becomes silence, so every
    cut's sound starts together with its picture."""
    pieces: list[str] = []
    for index, cut in enumerate(cuts):
        length = f"{cut.seconds:.3f}"
        if cut.has_sound:
            pieces.append(
                f"[{index}:a:0]aresample={AUDIO_SAMPLE_RATE},"
                "aformat=sample_fmts=fltp:channel_layouts=stereo,"
                f"apad,atrim=duration={length},asetpts=PTS-STARTPTS[sound{index}]"
            )
        else:
            pieces.append(
                f"anullsrc=r={AUDIO_SAMPLE_RATE}:cl=stereo,atrim=duration={length}[sound{index}]"
            )
    labels = [f"sound{index}" for index in range(len(cuts))]
    joined = _joined(labels, is_video=False, output_label="joined")
    # Silence after the last cut, while the picture holds its last frame.
    graph = ";".join([*pieces, joined, "[joined]apad[sound]"])
    return [
        ffmpeg_path, "-y", "-v", "error",
        *_cut_inputs(cuts),
        "-filter_complex", graph,
        "-map", "[sound]", "-vn",
        "-t", f"{seconds:.3f}",
        "-ar", str(AUDIO_SAMPLE_RATE), "-c:a", "pcm_s16le",
        str(output_path),
    ]  # fmt: skip


def import_audio(
    ffmpeg_path: str,
    source_path: Path,
    output_path: Path,
    seconds: float,
    start_seconds: float = 0.0,
) -> list[str]:
    """The sound of any audio or video file as a WAV exactly `seconds` long: padded with
    silence when shorter and cut when longer, so it ends together with the picture.
    start_seconds skips the start of the source (a song played from its chorus)."""
    return [
        ffmpeg_path, "-y", "-v", "error",
        "-ss", f"{start_seconds:.3f}",
        "-i", str(source_path),
        "-map", "0:a:0", "-vn",
        "-af", "apad", "-t", f"{seconds:.3f}",
        "-ar", str(AUDIO_SAMPLE_RATE), "-c:a", "pcm_s16le",
        str(output_path),
    ]  # fmt: skip


@dataclass(frozen=True)
class MusicPiece:
    """The part of a song that plays, and where in the take it comes in."""

    start_seconds: float
    end_seconds: float
    delay_seconds: float = 0.0


# A song cut before its end fades out over this long, so it does not stop dead.
MUSIC_CUT_FADE_SECONDS = 1.0


def import_music_piece(
    ffmpeg_path: str,
    source_path: Path,
    output_path: Path,
    seconds: float,
    piece: MusicPiece,
) -> list[str]:
    """A piece of a song as a WAV exactly `seconds` long (the take's length): the piece
    [start, end] of the song, entering `delay_seconds` into the take, silent before and
    after. A piece cut before the song's end fades out."""
    piece_seconds = piece.end_seconds - piece.start_seconds
    fade_seconds = min(MUSIC_CUT_FADE_SECONDS, piece_seconds / 2)
    fade_start = piece_seconds - fade_seconds
    delay_milliseconds = round(piece.delay_seconds * 1000)
    sound_filter = (
        f"afade=t=out:st={fade_start:.3f}:d={fade_seconds:.3f},"
        f"adelay={delay_milliseconds}:all=1,apad"
    )
    return [
        ffmpeg_path, "-y", "-v", "error",
        "-ss", f"{piece.start_seconds:.3f}", "-t", f"{piece_seconds:.3f}",
        "-i", str(source_path),
        "-map", "0:a:0", "-vn",
        "-af", sound_filter, "-t", f"{seconds:.3f}",
        "-ar", str(AUDIO_SAMPLE_RATE), "-c:a", "pcm_s16le",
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


@dataclass(frozen=True)
class BackgroundMusic:
    """A song under the whole clip, fading out over its last seconds."""

    path: Path
    clip_seconds: float


def measure_mix(
    ffmpeg_path: str,
    clip_path: Path,
    narration_path: Path,
    voice_filter: str,
    clip_has_audio: bool,
    music: BackgroundMusic | None = None,
    levels: MixLevels | None = None,
) -> list[str]:
    """Measures the final mix (the voice with the ducked game and music), sound only: they
    add to the voice, so the loudness target is applied to the mix, not to the voice alone."""
    graph = _audio_graph(
        voice_filter, clip_has_audio, measuring_filter(), music, levels or MixLevels()
    )
    return [
        ffmpeg_path, "-hide_banner", "-nostats",
        *_audio_inputs(clip_path, narration_path, music),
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
    music: BackgroundMusic | None = None,
    levels: MixLevels | None = None,
) -> list[str]:
    """Runs in the clip's folder, so the captions are read as legenda.ass. voice_filter
    evens out the voice before the mix; mix_filter brings the mix to the target."""
    captions = f"ass={ASS_FILE_NAME}:fontsdir={filter_path(fonts_dir)}"
    video = f"[0:v]{FIT_TO_FRAME},fps={FPS},{captions}[video]"
    mix_tail = f"{mix_filter},aresample={AUDIO_SAMPLE_RATE},{LIMITER}"
    audio = _audio_graph(voice_filter, clip_has_audio, mix_tail, music, levels or MixLevels())
    return [
        ffmpeg_path, "-y", "-v", "error",
        *_audio_inputs(clip_path, narration_path, music),
        "-filter_complex", ";".join([video, *audio]),
        "-map", "[video]", "-map", "[audio]",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
        "-r", str(FPS),
        "-c:a", "aac", "-b:a", "192k", "-ar", str(AUDIO_SAMPLE_RATE),
        "-movflags", "+faststart", "-shortest",
        str(output_path),
    ]  # fmt: skip


def _audio_inputs(
    clip_path: Path, narration_path: Path, music: BackgroundMusic | None
) -> list[str]:
    """Input 0 is the clip (picture and game sound), 1 the voice and 2, if any, the music."""
    inputs = ["-i", str(clip_path), "-i", str(narration_path)]
    if music is not None:
        inputs += ["-i", str(music.path)]
    return inputs


def _audio_graph(
    voice_filter: str,
    clip_has_audio: bool,
    mix_tail: str,
    music: BackgroundMusic | None,
    levels: MixLevels,
) -> list[str]:
    """The voice, with the game and the music each ducked under it; mix_tail runs on the
    result. The mix lasts as long as the voice (duration=first), which lasts as long as the
    take. loudnorm works at 192 kHz inside, so the voice goes back to 48 kHz after it.

    Each sound is set to its level after the ducking, never before: the compressor that
    ducks would squash a louder music back down (20% -> 100% came out only 6 dB louder, not
    14), and a quieter voice would duck the rest less. So the ducking always hears the
    sounds as they are, and the levels scale what comes out of it."""
    voice = f"[1:a]{voice_filter},aresample={AUDIO_SAMPLE_RATE},aformat=channel_layouts=stereo"
    voice_level = f"volume={levels.voice_gain:.2f}"
    backgrounds = _background_chains(clip_has_audio, music)
    if not backgrounds:
        return [f"{voice},{voice_level},{mix_tail}[audio]"]
    keys = "".join(f"[{name}key]" for name in backgrounds)
    graph = [f"{voice},asplit={len(backgrounds) + 1}[voicefull]{keys}"]
    graph.append(f"[voicefull]{voice_level}[voice]")
    gains = {"game": levels.scene_gain, "music": levels.music_gain}
    for name, chain in backgrounds.items():
        graph.append(f"{chain}[{name}]")
        graph.append(f"[{name}][{name}key]{DUCKING},volume={gains[name]:.2f}[{name}ducked]")
    ducked = "".join(f"[{name}ducked]" for name in backgrounds)
    graph.append(
        f"[voice]{ducked}amix=inputs={len(backgrounds) + 1}:duration=first:normalize=0,"
        f"{mix_tail}[audio]"
    )
    return graph


def _background_chains(clip_has_audio: bool, music: BackgroundMusic | None) -> dict[str, str]:
    """The sounds under the voice, by label: the game (or the video's own sound) and the
    music, before their levels (set after the ducking)."""
    stereo = f"aresample={AUDIO_SAMPLE_RATE},aformat=channel_layouts=stereo"
    chains: dict[str, str] = {}
    if clip_has_audio:
        chains["game"] = f"[0:a]{stereo},volume={GAME_VOLUME_DB}dB"
    if music is not None:
        fade_start = max(music.clip_seconds - MUSIC_FADE_SECONDS, 0.0)
        chains["music"] = f"[2:a]{stereo},afade=t=out:st={fade_start:.3f}:d={MUSIC_FADE_SECONDS}"
    return chains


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


def render_import_preview(
    ffmpeg_path: str,
    scene_path: Path,
    voice_path: Path,
    scene_has_audio: bool,
    output_path: Path,
    music: BackgroundMusic | None = None,
    levels: MixLevels | None = None,
) -> list[str]:
    """A light Ogg Theora preview of an imported take, without captions, to hear whether the
    sounds fit the picture before captioning: the same mix as the final video (levels,
    ducking, the music's fade), but without measuring the loudness first, so the volume is
    close to the final one, not the same."""
    audio = _audio_graph(VOICE_LEVELER, scene_has_audio, LIMITER, music, levels or MixLevels())
    video = f"[0:v]scale={REVIEW_VIDEO_WIDTH}:-2[video]"
    return [
        ffmpeg_path, "-y", "-v", "error",
        *_audio_inputs(scene_path, voice_path, music),
        "-filter_complex", ";".join([video, *audio]),
        "-map", "[video]", "-map", "[audio]",
        "-c:v", "libtheora", "-q:v", "6",
        "-c:a", "libvorbis", "-q:a", "4",
        str(output_path),
    ]  # fmt: skip


# The trimmer's copy of a video: small and at a low frame rate, so it is made in seconds
# (Theora encodes on one core) and seeks at once; any shape kept. 15 frames a second are
# plenty to choose where to cut. A key frame every second, so a seek lands at once.
PROXY_MAX_SIDE = 360
PROXY_FPS = 15
FILMSTRIP_FRAME_SIDE = 96


def render_clip_proxy(
    ffmpeg_path: str,
    video_path: Path,
    seconds: float,
    frame_count: int,
    proxy_path: Path,
    filmstrip_path: Path,
) -> list[str]:
    """In one run, so the video is decoded once: a light Ogg Theora copy of it, with its
    sound when it has one (the "?" lets a silent video through), because Godot plays only
    Theora; and frame_count frames spread evenly over it, each cropped to a square, side by
    side in one PNG: the strip under the trimmer's handles."""
    side = FILMSTRIP_FRAME_SIDE
    graph = (
        f"[0:v]fps={PROXY_FPS},scale={PROXY_MAX_SIDE}:{PROXY_MAX_SIDE}:"
        "force_original_aspect_ratio=decrease:force_divisible_by=2,split=2[proxy][frames];"
        f"[frames]fps={frame_count}/{seconds:.3f},"
        f"scale={side}:{side}:force_original_aspect_ratio=increase,crop={side}:{side},"
        f"tile={frame_count}x1[filmstrip]"
    )
    return [
        ffmpeg_path, "-y", "-v", "error",
        "-i", str(video_path),
        "-filter_complex", graph,
        "-map", "[proxy]", "-map", "0:a:0?",
        "-c:v", "libtheora", "-q:v", "5", "-g", str(PROXY_FPS),
        "-c:a", "libvorbis", "-q:a", "3",
        str(proxy_path),
        "-map", "[filmstrip]", "-frames:v", "1", "-update", "1",
        str(filmstrip_path),
    ]  # fmt: skip


# The timeline's picture of a sound: wide enough for a long take, one channel, on a square
# root scale so a voice does not look flat.
WAVEFORM_SIZE = "1600x120"


def render_audio_proxy(
    ffmpeg_path: str, audio_path: Path, proxy_path: Path, waveform_path: Path
) -> list[str]:
    """In one run: the sound of any audio or video file as Ogg Vorbis, which Godot plays
    (it does not play m4a or aac), and its waveform as a PNG for the timeline."""
    graph = (
        "[0:a:0]asplit=2[sound][wave];"
        f"[wave]aformat=channel_layouts=mono,showwavespic=s={WAVEFORM_SIZE}:colors=white:scale=sqrt[waveform]"
    )
    return [
        ffmpeg_path, "-y", "-v", "error",
        "-i", str(audio_path),
        "-filter_complex", graph,
        "-map", "[sound]", "-c:a", "libvorbis", "-q:a", "4",
        str(proxy_path),
        "-map", "[waveform]", "-frames:v", "1", "-update", "1",
        str(waveform_path),
    ]  # fmt: skip
