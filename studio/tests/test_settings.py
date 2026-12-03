import tempfile
from pathlib import Path

import pytest

from studio.settings import PROJECT_ROOT, StudioSettings


@pytest.fixture
def default_settings() -> StudioSettings:
    """Only the defaults: model_construct reads neither studio/.env nor the environment."""
    return StudioSettings.model_construct()


def test_the_studio_cache_is_inside_the_project_by_default(
    default_settings: StudioSettings,
) -> None:
    assert default_settings.studio_cache_dir == PROJECT_ROOT / ".studio-cache"


def test_the_studio_cache_is_not_the_system_temporary_folder(
    default_settings: StudioSettings,
) -> None:
    assert not default_settings.studio_cache_dir.is_relative_to(Path(tempfile.gettempdir()))


def test_the_studio_cache_can_be_chosen(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    # An environment variable wins over studio/.env.
    monkeypatch.setenv("STUDIO_CACHE_DIR", str(tmp_path))

    assert StudioSettings().studio_cache_dir == tmp_path
