import json
from pathlib import Path

from src.domain.society.audit import AuditEntry, Stage
from src.domain.society.sim_time import SimTime
from src.infrastructure.society_audit_trail import JsonlAuditTrail

DAWN = AuditEntry(1, SimTime(1, 360), Stage.EVENT, "world", "amanheceu", {"kind": "day_started"})


def test_the_jsonl_trail_appends_one_readable_line_per_entry(tmp_path: Path) -> None:
    path = tmp_path / "society" / "cena.jsonl"
    trail = JsonlAuditTrail(path)

    trail.record(DAWN)
    trail.record(DAWN)

    lines = path.read_text(encoding="utf-8").splitlines()
    assert (len(lines), json.loads(lines[0])["text"]) == (2, "amanheceu")


def test_a_narrated_line_tells_step_time_stage_agent_and_proof() -> None:
    assert DAWN.narrated() == (
        "#001 dia 1, 06:00 | evento          | world: amanheceu  [kind=day_started]"
    )
