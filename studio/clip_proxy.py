"""What the world's trimmer and timeline need from a video or a sound, to cut them by
dragging instead of typing seconds: for a video, a light copy it can play and seek at
once (Ogg Theora, the format Godot plays) and a strip of frames to draw under the
handles; for a sound (the narration, the music), an Ogg Vorbis copy and its waveform.

Both are made once per video and kept in a cache folder, under a name that changes when
the video changes (its path, size and modification time): choosing the same video again
costs only a ffprobe. The video itself is only read.
"""

import hashlib
from dataclasses import dataclass
from pathlib import Path

from studio import export_commands
from studio.finalizing import ToolRunner
from studio.reels_importing import MediaTools, ReelsImportError, duration_seconds

PROXY_FILE_NAME = "proxy.ogv"
AUDIO_PROXY_FILE_NAME = "som.ogg"
WAVEFORM_FILE_NAME = "onda.png"
FILMSTRIP_FILE_NAME = "quadros.png"
FILMSTRIP_FRAME_COUNT = 10
KEY_LENGTH = 16


@dataclass(frozen=True)
class ClipProxy:
    proxy_path: Path
    filmstrip_path: Path
    seconds: float
    """The video's length: the proxy's and the filmstrip's too."""


def proxy_folder(video_path: Path, cache_dir: Path) -> Path:
    """The video's own folder in the cache, named after the video as it is now."""
    status = video_path.stat()
    identity = f"{video_path.resolve()}|{status.st_size}|{status.st_mtime_ns}"
    digest = hashlib.sha1(identity.encode("utf-8"), usedforsecurity=False).hexdigest()
    key = digest[:KEY_LENGTH]
    return cache_dir / key


def make_clip_proxy(
    video_path: Path, cache_dir: Path, tools: MediaTools, runner: ToolRunner
) -> ClipProxy:
    """The video's proxy and filmstrip, made only when the cache does not have them yet."""
    if not video_path.is_file():
        raise ReelsImportError(f"Arquivo não encontrado: {video_path}")
    seconds = duration_seconds(video_path, tools, runner)
    folder = proxy_folder(video_path, cache_dir)
    proxy = ClipProxy(folder / PROXY_FILE_NAME, folder / FILMSTRIP_FILE_NAME, seconds)
    if proxy.proxy_path.is_file() and proxy.filmstrip_path.is_file():
        return proxy
    folder.mkdir(parents=True, exist_ok=True)
    runner.run(
        export_commands.render_clip_proxy(
            tools.ffmpeg_path,
            video_path,
            seconds,
            FILMSTRIP_FRAME_COUNT,
            proxy.proxy_path,
            proxy.filmstrip_path,
        )
    )
    return proxy


@dataclass(frozen=True)
class AudioProxy:
    proxy_path: Path
    waveform_path: Path
    seconds: float


def make_audio_proxy(
    audio_path: Path, cache_dir: Path, tools: MediaTools, runner: ToolRunner
) -> AudioProxy:
    """The sound's Ogg copy and waveform, made only when the cache does not have them yet."""
    if not audio_path.is_file():
        raise ReelsImportError(f"Arquivo não encontrado: {audio_path}")
    seconds = duration_seconds(audio_path, tools, runner)
    folder = proxy_folder(audio_path, cache_dir)
    proxy = AudioProxy(folder / AUDIO_PROXY_FILE_NAME, folder / WAVEFORM_FILE_NAME, seconds)
    if proxy.proxy_path.is_file() and proxy.waveform_path.is_file():
        return proxy
    folder.mkdir(parents=True, exist_ok=True)
    runner.run(
        export_commands.render_audio_proxy(
            tools.ffmpeg_path, audio_path, proxy.proxy_path, proxy.waveform_path
        )
    )
    return proxy
