import tempfile
from pathlib import Path

import pytest

from studio.settings import PROJECT_ROOT, StudioSettings


@pytest.fixture
def settings(monkeypatch: pytest.MonkeyPatch) -> StudioSettings:
    """The defaults, without the developer's studio/.env or environment."""
    monkeypatch.delenv("STUDIO_CACHE_DIR", raising=False)
    return StudioSettings(_env_file=None)


def test_the_studio_cache_is_inside_the_project_by_default(settings: StudioSettings) -> None:
    assert settings.studio_cache_dir == PROJECT_ROOT / ".studio-cache"


def test_the_studio_cache_is_not_the_system_temporary_folder(settings: StudioSettings) -> None:
    assert not settings.studio_cache_dir.is_relative_to(Path(tempfile.gettempdir()))


def test_the_studio_cache_can_be_chosen(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("STUDIO_CACHE_DIR", str(tmp_path))

    assert StudioSettings(_env_file=None).studio_cache_dir == tmp_path
