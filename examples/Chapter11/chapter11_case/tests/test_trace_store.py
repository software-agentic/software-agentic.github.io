import json
from pathlib import Path

from chapter11_case.skill_evolution.trace_store import (
    SkillIdentity,
    TaskIdentity,
    TraceStore,
)


CASE_ROOT = Path(__file__).resolve().parents[1]
SKILL = SkillIdentity("sqlite-schema-change-core", 1)


def trace(trace_id: str, error_type: str = "duplicate_column") -> dict:
    return {
        "trace_id": trace_id,
        "model": "external-commercial",
        "outcome": {
            "status": "failed",
            "error_type": error_type,
            "message": "duplicate column name: example",
            "confirmed": True,
        },
        "events": [
            {"type": "migration", "attempt": 1, "status": "passed"},
            {"type": "migration", "attempt": 2, "status": "failed"},
        ],
    }


def test_record_and_link_counts_distinct_tasks_not_repeated_runs(tmp_path):
    store = TraceStore(tmp_path / "traces.jsonl")
    first = store.record_and_link(
        TaskIdentity("add_location", "保管場所列の追加"), SKILL, trace("tr-1")
    )
    store.record_and_link(
        TaskIdentity("add_location", "保管場所列の再試行"), SKILL, trace("tr-2")
    )
    store.record_and_link(
        TaskIdentity("add_order_unit", "発注単位列の追加"), SKILL, trace("tr-3")
    )

    assert first.error_type == "duplicate_column"
    assert first.related_key == "sqlite-schema-change-core@1:duplicate_column"
    assert store.count_related(SKILL, "duplicate_column") == 2


def test_load_related_returns_only_requested_llm_fields(tmp_path):
    store = TraceStore(tmp_path / "traces.jsonl")
    store.record_and_link(
        TaskIdentity("add_location", "保管場所列の追加"), SKILL, trace("tr-1")
    )

    context = store.load_related(
        SKILL,
        "duplicate_column",
        fields=("task_id", "task_summary", "error_type", "message", "events"),
    )

    assert context == [
        {
            "task_id": "add_location",
            "task_summary": "保管場所列の追加",
            "error_type": "duplicate_column",
            "message": "duplicate column name: example",
            "events": [
                {"type": "migration", "attempt": 1, "status": "passed"},
                {"type": "migration", "attempt": 2, "status": "failed"},
            ],
        }
    ]
    assert "model" not in context[0]
    assert "related_key" not in context[0]


def test_fixture_contains_three_related_tasks_and_one_unrelated_problem():
    store = TraceStore(CASE_ROOT / "fixtures/evolution-traces.jsonl")

    assert store.count_related(SKILL, "duplicate_column") == 3
    assert store.count_related(SKILL, "migration_timeout") == 1
    records = [
        json.loads(line)
        for line in (CASE_ROOT / "fixtures/evolution-traces.jsonl")
        .read_text(encoding="utf-8")
        .splitlines()
    ]
    assert {record["task"]["id"] for record in records[:3]} == {
        "add_storage_location",
        "add_lead_time_days",
        "add_order_unit",
    }
