"""The society reads only the database connection keys, from its checkout or the main one."""

from pathlib import Path

import pytest

from src.infrastructure.society_database import (
    database_env_file,
    society_database_settings,
    society_discoveries_dir,
)

FAKE_ENV = "MEMORY_DB_PASSWORD=fake-db-password\nMEMORY_DB_PORT=5999\nANTHROPIC_API_KEY=fake-key\n"


@pytest.fixture
def worktree(tmp_path: Path) -> Path:
    """A main checkout with brain/.env and a worktree of it without one."""
    main, tree = tmp_path / "main", tmp_path / "tree"
    (main / "brain").mkdir(parents=True)
    (main / "brain" / ".env").write_text(FAKE_ENV, encoding="utf-8")
    tree.mkdir()
    (tree / ".git").write_text(
        f"gitdir: {main / '.git' / 'worktrees' / 'tree'}\n", encoding="utf-8"
    )
    return tree


def test_a_worktree_uses_the_main_checkout_env_file(worktree: Path) -> None:
    assert database_env_file(worktree) == worktree.parent / "main" / "brain" / ".env"


def test_a_checkout_without_any_env_file_has_none(tmp_path: Path) -> None:
    assert database_env_file(tmp_path) is None


def test_only_the_database_connection_keys_are_taken(worktree: Path) -> None:
    settings = society_database_settings(worktree)

    assert (
        settings.memory_db_password.get_secret_value(),
        settings.memory_db_port,
        "fake-key" in settings.model_dump_json(),
    ) == ("fake-db-password", 5999, False)


def test_the_discoveries_folder_comes_from_its_key_or_the_default(worktree: Path) -> None:
    default = society_discoveries_dir(worktree)
    env_file = worktree.parent / "main" / "brain" / ".env"
    env_file.write_text(FAKE_ENV + "DISCOVERIES_DIR=descobertas\n", encoding="utf-8")

    assert (default, society_discoveries_dir(worktree)) == (
        worktree / "discoveries",
        worktree / "descobertas",
    )
