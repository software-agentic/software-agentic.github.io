"""実行軌跡をタスク、Skill版、問題と関連付けてJSONLへ保存する。"""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path


LLM_INPUT_FIELDS = (
    "task_id",
    "task_summary",
    "error_type",
    "message",
    "events",
)


@dataclass(frozen=True)
class TaskIdentity:
    id: str
    summary: str


@dataclass(frozen=True)
class SkillIdentity:
    id: str
    version: int


@dataclass(frozen=True)
class TraceRecord:
    trace_id: str
    task: TaskIdentity
    skill: SkillIdentity
    model: str
    status: str
    error_type: str
    message: str
    confirmed: bool
    events: tuple[dict, ...]
    related_key: str

    @classmethod
    def from_dict(cls, value: dict) -> "TraceRecord":
        task = value["task"]
        skill = value["skill"]
        outcome = value["outcome"]
        return cls(
            trace_id=value["trace_id"],
            task=TaskIdentity(task["id"], task["summary"]),
            skill=SkillIdentity(skill["id"], int(skill["version"])),
            model=value["model"],
            status=outcome["status"],
            error_type=outcome["error_type"],
            message=outcome["message"],
            confirmed=bool(outcome["confirmed"]),
            events=tuple(value.get("events", ())),
            related_key=value["related_key"],
        )

    def to_dict(self) -> dict:
        return {
            "trace_id": self.trace_id,
            "task": {"id": self.task.id, "summary": self.task.summary},
            "skill": {"id": self.skill.id, "version": self.skill.version},
            "model": self.model,
            "outcome": {
                "status": self.status,
                "error_type": self.error_type,
                "message": self.message,
                "confirmed": self.confirmed,
            },
            "events": list(self.events),
            "related_key": self.related_key,
        }

    def llm_context(self, fields: tuple[str, ...]) -> dict:
        available = {
            "task_id": self.task.id,
            "task_summary": self.task.summary,
            "error_type": self.error_type,
            "message": self.message,
            "events": list(self.events),
            "model": self.model,
            "trace_id": self.trace_id,
        }
        unknown = set(fields) - set(available)
        if unknown:
            raise ValueError(f"unknown LLM input fields: {sorted(unknown)}")
        return {field: available[field] for field in fields}


class TraceStore:
    def __init__(self, path: str | Path):
        self.path = Path(path).resolve()

    def record_and_link(
        self,
        task: TaskIdentity,
        current_skill: SkillIdentity,
        trace: dict,
    ) -> TraceRecord:
        outcome = trace["outcome"]
        error_type = outcome["error_type"]
        related_key = _related_key(current_skill, error_type)
        record = TraceRecord(
            trace_id=trace["trace_id"],
            task=task,
            skill=current_skill,
            model=trace["model"],
            status=outcome["status"],
            error_type=error_type,
            message=outcome["message"],
            confirmed=bool(outcome["confirmed"]),
            events=tuple(trace.get("events", ())),
            related_key=related_key,
        )
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(record.to_dict(), ensure_ascii=False) + "\n")
        return record

    def count_related(
        self,
        current_skill: SkillIdentity,
        error_type: str,
    ) -> int:
        key = _related_key(current_skill, error_type)
        return len(
            {
                record.task.id
                for record in self._records()
                if record.related_key == key and record.confirmed
            }
        )

    def load_related(
        self,
        current_skill: SkillIdentity,
        error_type: str,
        *,
        fields: tuple[str, ...] = LLM_INPUT_FIELDS,
    ) -> list[dict]:
        key = _related_key(current_skill, error_type)
        return [
            record.llm_context(fields)
            for record in self._records()
            if record.related_key == key and record.confirmed
        ]

    def _records(self) -> tuple[TraceRecord, ...]:
        if not self.path.is_file():
            return ()
        return tuple(
            TraceRecord.from_dict(json.loads(line))
            for line in self.path.read_text(encoding="utf-8").splitlines()
            if line.strip()
        )


def _related_key(skill: SkillIdentity, error_type: str) -> str:
    return f"{skill.id}@{skill.version}:{error_type}"
