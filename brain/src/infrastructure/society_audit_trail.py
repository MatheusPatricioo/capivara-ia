"""Where the social loop's audit entries go: memory (tests, the scene) or a JSONL file."""

import json
from pathlib import Path

from src.application.society.ports import AuditTrail
from src.domain.society.audit import AuditEntry


class InMemoryAuditTrail:
    def __init__(self) -> None:
        self.entries: list[AuditEntry] = []

    def record(self, entry: AuditEntry) -> None:
        self.entries.append(entry)


class JsonlAuditTrail:
    """One JSON object per line, appended as the loop goes, readable with any editor."""

    def __init__(self, path: Path) -> None:
        self._path = path
        path.parent.mkdir(parents=True, exist_ok=True)

    def record(self, entry: AuditEntry) -> None:
        with self._path.open("a", encoding="utf-8") as log:
            log.write(json.dumps(entry.as_record(), ensure_ascii=False) + "\n")


class ConsoleAuditTrail:
    """Prints each entry as it happens, one readable line, for watching a live world."""

    def record(self, entry: AuditEntry) -> None:
        print(entry.narrated(), flush=True)


class TeeAuditTrail:
    """Sends each entry to several trails."""

    def __init__(self, *trails: AuditTrail) -> None:
        self._trails = trails

    def record(self, entry: AuditEntry) -> None:
        for trail in self._trails:
            trail.record(entry)
