"""The garden society's way into the project's PostgreSQL, taking as little as it can.

From brain/.env it reads only the database connection keys (MEMORY_DB_...) and where the
older brain keeps its discoveries (DISCOVERIES_DIR), never an API key or another service's
secret. In a git worktree, which has no brain/.env of its own,
it reads the main checkout's. It only adds the society's own tables
(brain/database/init/*_create_society*.sql): the capybara's are never touched from here.
"""

from pathlib import Path

import psycopg
from dotenv import dotenv_values

from src.infrastructure.memory_database import CONNECT_TIMEOUT_SECONDS, SCHEMA_DIR
from src.infrastructure.settings import PROJECT_ROOT, Settings

DATABASE_KEY_PREFIX = "MEMORY_DB_"
SOCIETY_SCHEMA_GLOB = "*_create_society*.sql"
WORKTREE_GITDIR_PREFIX = "gitdir:"
DISCOVERIES_KEY = "DISCOVERIES_DIR"
DEFAULT_DISCOVERIES = "discoveries"


def society_database_settings(project_root: Path = PROJECT_ROOT) -> Settings:
    """Settings with only the connection keys from the env file; defaults for everything else."""
    env_file = database_env_file(project_root)
    keys = {} if env_file is None else dotenv_values(env_file)
    connection = {
        key.lower(): value
        for key, value in keys.items()
        if key.upper().startswith(DATABASE_KEY_PREFIX) and value is not None
    }
    # model_validate takes only these values: no env file, no environment variable.
    return Settings.model_validate(connection)


def society_discoveries_dir(project_root: Path = PROJECT_ROOT) -> Path:
    """The older brain's discoveries folder: DISCOVERIES_DIR from the env file (the only other
    key read from it), relative to the project root, or discoveries/ there by default."""
    env_file = database_env_file(project_root)
    value = None if env_file is None else dotenv_values(env_file).get(DISCOVERIES_KEY)
    return project_root / (value or DEFAULT_DISCOVERIES)


def database_env_file(project_root: Path) -> Path | None:
    """brain/.env of this checkout or, in a worktree, of the main checkout; None if neither."""
    own = project_root / "brain" / ".env"
    if own.is_file():
        return own
    git_link = project_root / ".git"
    if not git_link.is_file():
        return None
    # A worktree's .git file reads "gitdir: <main>/.git/worktrees/<name>".
    gitdir = Path(git_link.read_text(encoding="utf-8").removeprefix(WORKTREE_GITDIR_PREFIX).strip())
    main = gitdir.parents[2] / "brain" / ".env"
    return main if main.is_file() else None


def apply_society_schema(settings: Settings) -> None:
    """Creates the society's tables when missing (CREATE TABLE IF NOT EXISTS only).

    Raises psycopg.Error when the database is offline.
    """
    with psycopg.connect(
        settings.memory_db_conninfo(), connect_timeout=CONNECT_TIMEOUT_SECONDS
    ) as connection:
        for schema_file in sorted(SCHEMA_DIR.glob(SOCIETY_SCHEMA_GLOB)):
            connection.execute(schema_file.read_text(encoding="utf-8"))
