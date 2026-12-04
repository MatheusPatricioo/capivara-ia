from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parent.parent


class StudioSettings(BaseSettings):
    """Where the clips live and which programs edit them. Read from the environment or
    from studio/.env, like CLIPS_DIR=D:\\clipes."""

    model_config = SettingsConfigDict(env_file=PROJECT_ROOT / "studio" / ".env", extra="ignore")

    # The same folder the world (Reels button) and record_clip.ps1 save clips to.
    clips_dir: Path = Path("D:/clipes")
    # Light copies, filmstrips and previews, made again when missing. Inside the project
    # (on the same disk as it, and ignored by Git), never in the system's temporary folder,
    # which is on C.
    studio_cache_dir: Path = PROJECT_ROOT / ".studio-cache"
    # ffmpeg.exe and ffplay.exe; by default, the ones on the PATH.
    ffmpeg_path: str = "ffmpeg"
    ffplay_path: str = "ffplay"
    ffprobe_path: str = "ffprobe"
    # Whisper for the captions: tiny, base, small, medium or large-v3. Bigger hears better
    # but is slower; "small" is good for a clear narration on the CPU.
    whisper_model: str = "small"
    whisper_language: str = "pt"
    # "cpu" works everywhere; "cuda" uses an NVIDIA graphics card (with float16).
    whisper_device: str = "cpu"
    whisper_compute_type: str = "int8"
