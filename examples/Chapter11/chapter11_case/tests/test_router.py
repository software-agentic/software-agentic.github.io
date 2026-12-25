import json
from pathlib import Path

from chapter11_case.runtime_extension.router import (
    DataReference,
    ModelProfile,
    RoutingContext,
    SkillRouter,
)


CASE_ROOT = Path(__file__).resolve().parents[1]


def router(registry_path: Path | None = None) -> SkillRouter:
    return SkillRouter(registry_path or CASE_ROOT / "skill-registry.json")


def context(model: ModelProfile, *classifications: str) -> RoutingContext:
    references = tuple(
        DataReference(f"reference-{index}", classification)
        for index, classification in enumerate(classifications, start=1)
    )
    return RoutingContext(model=model, referenced_data=references)


def test_external_commercial_model_loads_only_public_core():
    decision = router().resolve_skills(
        "inventory-schema-change",
        context(ModelProfile.external_commercial(), "public"),
    )

    assert [skill.id for skill in decision.loaded_skills] == [
        "sqlite-schema-change-core"
    ]
    assert [skill.id for skill in decision.rejected_skills] == [
        "inventory-schema-internal"
    ]
    assert decision.error is None


def test_internal_model_with_public_data_does_not_materialize_internal_skill(tmp_path):
    skill_router = router()
    decision = skill_router.resolve_skills(
        "inventory-schema-change",
        context(ModelProfile.internal_local(), "public"),
    )
    assert decision.error is None
    assert [skill.id for skill in decision.loaded_skills] == ["sqlite-schema-change-core"]
    assert [skill.id for skill in decision.rejected_skills] == ["inventory-schema-internal"]
    skill_router.materialize(decision, tmp_path)
    assert (tmp_path / ".agents/skills/sqlite-schema-change-core/SKILL.md").exists()
    assert not (tmp_path / ".agents/skills/inventory-schema-internal").exists()


def test_internal_model_combines_public_core_and_internal_extension():
    decision = router().resolve_skills(
        "inventory-schema-change",
        context(ModelProfile.internal_local(), "public", "internal"),
    )

    assert [skill.id for skill in decision.loaded_skills] == [
        "sqlite-schema-change-core",
        "inventory-schema-internal",
    ]
    assert decision.error is None


def test_external_model_with_internal_data_returns_error_before_materialization(
    tmp_path,
):
    decision = router().resolve_skills(
        "inventory-schema-change",
        context(ModelProfile.external_commercial(), "public", "internal"),
    )

    assert decision.loaded_skills == ()
    assert decision.error == "internal data requires an internal model"
    assert router().materialize(decision, tmp_path) == ()
    assert not (tmp_path / ".agents" / "skills").exists()


def test_materialize_copies_only_approved_skills(tmp_path):
    skill_router = router()
    decision = skill_router.resolve_skills(
        "inventory-schema-change",
        context(ModelProfile.external_commercial(), "public"),
    )

    copied = skill_router.materialize(decision, tmp_path)

    assert copied == (tmp_path / ".agents/skills/sqlite-schema-change-core",)
    assert (copied[0] / "SKILL.md").is_file()
    assert not (tmp_path / ".agents/skills/inventory-schema-internal").exists()


def test_default_version_switch_changes_future_route_decisions(tmp_path):
    registry_copy = tmp_path / "skill-registry.json"
    registry_copy.write_text(
        (CASE_ROOT / "skill-registry.json").read_text(encoding="utf-8"),
        encoding="utf-8",
    )
    records = json.loads(registry_copy.read_text(encoding="utf-8"))
    for record in records:
        if record["id"] == "sqlite-schema-change-core":
            record["default_version"] = 2
    registry_copy.write_text(json.dumps(records), encoding="utf-8")

    decision = router(registry_copy).resolve_skills(
        "inventory-schema-change",
        context(ModelProfile.external_commercial(), "public"),
    )

    assert decision.loaded_skills[0].version == 2
