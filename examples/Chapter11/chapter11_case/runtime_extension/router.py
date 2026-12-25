"""利用モデルと参照データをSkill本文の読込み前に検査するRouter。"""
from __future__ import annotations

import hashlib
import json
import shutil
from dataclasses import dataclass
from pathlib import Path


CLASSIFICATION_LEVEL = {"public": 0, "internal": 1, "confidential": 2}


@dataclass(frozen=True)
class ModelProfile:
    id: str
    is_external: bool
    maximum_classification: str

    @classmethod
    def external_commercial(cls) -> "ModelProfile":
        return cls("external-commercial", True, "public")

    @classmethod
    def internal_local(cls) -> "ModelProfile":
        return cls("internal-local", False, "confidential")


@dataclass(frozen=True)
class DataReference:
    name: str
    classification: str


@dataclass(frozen=True)
class RoutingContext:
    model: ModelProfile
    referenced_data: tuple[DataReference, ...]


@dataclass(frozen=True)
class SkillRecord:
    id: str
    version: int
    capability: str
    visibility: str
    allowed_models: tuple[str, ...]
    extends: str | None
    path: str
    default_version: int

    @classmethod
    def from_dict(cls, value: dict) -> "SkillRecord":
        return cls(
            id=value["id"],
            version=int(value["version"]),
            capability=value["capability"],
            visibility=value["visibility"],
            allowed_models=tuple(value["allowed_models"]),
            extends=value.get("extends"),
            path=value["path"],
            default_version=int(value["default_version"]),
        )


@dataclass(frozen=True)
class RouteDecision:
    loaded_skills: tuple[SkillRecord, ...]
    rejected_skills: tuple[SkillRecord, ...]
    reasons: tuple[str, ...]
    error: str | None
    decision_id: str

    def to_dict(self) -> dict:
        return {
            "loaded_skills": [f"{skill.id}@{skill.version}" for skill in self.loaded_skills],
            "rejected_skills": [
                f"{skill.id}@{skill.version}" for skill in self.rejected_skills
            ],
            "reasons": list(self.reasons),
            "error": self.error,
            "decision_id": self.decision_id,
        }


class SkillRouter:
    def __init__(self, registry_path: str | Path):
        self.registry_path = Path(registry_path).resolve()
        raw = json.loads(self.registry_path.read_text(encoding="utf-8"))
        self.records = tuple(SkillRecord.from_dict(item) for item in raw)

    def resolve_skills(
        self,
        capability: str,
        context: RoutingContext,
    ) -> RouteDecision:
        self._validate_context(context)
        candidates = self._default_candidates(capability)
        internal_references = tuple(
            reference
            for reference in context.referenced_data
            if CLASSIFICATION_LEVEL[reference.classification]
            > CLASSIFICATION_LEVEL["public"]
        )
        if context.model.is_external and internal_references:
            names = ", ".join(reference.name for reference in internal_references)
            reason = f"internal references are not available to {context.model.id}: {names}"
            return self._decision(
                (),
                candidates,
                (reason,),
                "internal data requires an internal model",
                capability,
                context,
            )

        loaded: list[SkillRecord] = []
        rejected: list[SkillRecord] = []
        reasons: list[str] = []
        for skill in candidates:
            visible = (
                CLASSIFICATION_LEVEL[skill.visibility]
                <= CLASSIFICATION_LEVEL[context.model.maximum_classification]
            )
            allowed = context.model.id in skill.allowed_models
            # Public-only tasks do not acquire internal context through skills.
            needed = bool(internal_references) or skill.visibility == "public"
            if visible and allowed and needed:
                loaded.append(skill)
            else:
                rejected.append(skill)
                policy = "model access policy" if not (visible and allowed) else "public-only task policy"
                reasons.append(f"{skill.id}@{skill.version} rejected by {policy}")
        loaded.sort(key=lambda item: (item.extends is not None, item.id))
        rejected.sort(key=lambda item: item.id)
        return self._decision(
            tuple(loaded),
            tuple(rejected),
            tuple(reasons),
            None,
            capability,
            context,
        )

    @staticmethod
    def _validate_context(context: RoutingContext) -> None:
        if context.model.maximum_classification not in CLASSIFICATION_LEVEL:
            raise ValueError(
                f"unknown model classification: {context.model.maximum_classification}"
            )
        if not context.referenced_data:
            raise ValueError("at least one referenced data item is required")
        for reference in context.referenced_data:
            if reference.classification not in CLASSIFICATION_LEVEL:
                raise ValueError(
                    f"unknown data classification: {reference.classification}"
                )

    def _default_candidates(self, capability: str) -> tuple[SkillRecord, ...]:
        matches = [record for record in self.records if record.capability == capability]
        defaults = [record for record in matches if record.version == record.default_version]
        if not defaults:
            raise LookupError(f"no default skill for capability: {capability}")
        return tuple(defaults)

    @staticmethod
    def _decision(
        loaded: tuple[SkillRecord, ...],
        rejected: tuple[SkillRecord, ...],
        reasons: tuple[str, ...],
        error: str | None,
        capability: str,
        context: RoutingContext,
    ) -> RouteDecision:
        material = json.dumps(
            {
                "capability": capability,
                "model": context.model.id,
                "references": [
                    [reference.name, reference.classification]
                    for reference in context.referenced_data
                ],
                "loaded": [f"{skill.id}@{skill.version}" for skill in loaded],
                "rejected": [f"{skill.id}@{skill.version}" for skill in rejected],
                "error": error,
            },
            sort_keys=True,
        )
        decision_id = hashlib.sha256(material.encode()).hexdigest()[:12]
        return RouteDecision(loaded, rejected, reasons, error, decision_id)

    def materialize(
        self,
        decision: RouteDecision,
        workspace: str | Path,
    ) -> tuple[Path, ...]:
        if decision.error or not decision.loaded_skills:
            return ()
        target_root = Path(workspace) / ".agents" / "skills"
        copied: list[Path] = []
        for skill in decision.loaded_skills:
            source = (self.registry_path.parent / skill.path).resolve()
            if not source.is_dir():
                raise FileNotFoundError(source)
            target = target_root / skill.id
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copytree(source, target)
            copied.append(target)
        return tuple(copied)


def resolve_skills(
    capability: str,
    context: RoutingContext,
) -> RouteDecision:
    registry = Path(__file__).resolve().parents[1] / "skill-registry.json"
    return SkillRouter(registry).resolve_skills(capability, context)
