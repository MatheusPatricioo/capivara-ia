from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parent.parent


class StudioSettings(BaseSettings):
    """Where the clips live and which programs edit them. Read from the environment or
    from studio/.env, like CLIPS_DIR=D:\\clipes."""

    model_config = SettingsConfigDict(env_file=PROJECT_ROOT / "studio" / ".env", extra="ignore")

    # The same folder the world (Reels button) and record_clip.ps1 save clips to.
    clips_dir: Path = Path("D:/clipes")
    # ffmpeg.exe and ffplay.exe; by default, the ones on the PATH.
    ffmpeg_path: str = "ffmpeg"
    ffplay_path: str = "ffplay"
    ffprobe_path: str = "ffprobe"
