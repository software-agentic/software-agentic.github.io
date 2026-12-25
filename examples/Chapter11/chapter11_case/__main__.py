"""`python -m chapter11_case` のコマンドライン入口。"""
from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path

from .runtime_extension.development import (
    ReconfigurationRequired,
    run_development_demo,
)
from .runtime_extension.router import (
    CLASSIFICATION_LEVEL,
    DataReference,
    ModelProfile,
    RoutingContext,
    SkillRouter,
)
from .runtime_extension.smoke import run_smoke
from .skill_evolution.evaluation import evaluate_candidate
from .skill_evolution.evolution import (
    evolve_with_codex,
    promote_candidate,
    rollback_default,
)


CASE_ROOT = Path(__file__).resolve().parent
MODELS = ("external-commercial", "internal-local")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Chapter 11 Skill Router demo")
    commands = parser.add_subparsers(dest="command", required=True)

    route = commands.add_parser("route")
    route.add_argument("--capability", default="inventory-schema-change")
    route.add_argument("--model", choices=MODELS, required=True)
    route.add_argument("--reference", action="append", default=[])
    route.add_argument("--workspace", type=Path)

    develop = commands.add_parser("develop")
    develop.add_argument("--model", choices=MODELS, default="external-commercial")
    develop.add_argument("--reference", action="append", default=[])
    develop.add_argument("--attempts", type=int, default=2)
    develop.add_argument("--keep-workspace", action="store_true")

    evaluate = commands.add_parser("evaluate")
    evaluate.add_argument("--candidate", type=Path, required=True)

    evolve = commands.add_parser("evolve")
    evolve.add_argument("--executor", choices=["codex", "codex-cli"], required=True)
    evolve.add_argument("--skill", choices=["sqlite-schema-change-core"], required=True)
    evolve.add_argument("--from-version", choices=[1], type=int, required=True)
    evolve.add_argument("--traces", type=Path, required=True)
    evolve.add_argument("--output", type=Path, required=True)

    promote = commands.add_parser("promote")
    promote.add_argument("--candidate", type=Path, required=True)
    promote.add_argument("--approved-by", required=True)
    promote.add_argument("--registry-copy", type=Path, required=True)

    rollback = commands.add_parser("rollback")
    rollback.add_argument("--skill", choices=["sqlite-schema-change-core"], required=True)
    rollback.add_argument("--to-version", choices=[1, 2], type=int, required=True)
    rollback.add_argument("--approved-by", required=True)
    rollback.add_argument("--registry-copy", type=Path, required=True)

    commands.add_parser("smoke")

    args = parser.parse_args(argv)
    if args.command == "route":
        context = _context(args.model, args.reference)
        router = SkillRouter(CASE_ROOT / "skill-registry.json")
        decision = router.resolve_skills(args.capability, context)
        if args.workspace and not decision.error:
            router.materialize(decision, args.workspace)
        print(json.dumps(decision.to_dict(), ensure_ascii=False, indent=2))
        return 2 if decision.error else 0
    if args.command == "develop":
        try:
            result = run_development_demo(
                context=_context(args.model, args.reference),
                attempts=args.attempts,
                keep_workspace=args.keep_workspace,
            )
        except ReconfigurationRequired as error:
            print(
                json.dumps(
                    {
                        "success": False,
                        "reconfiguration_required": True,
                        "attempt": error.attempt,
                        "error": error.reason,
                    },
                    ensure_ascii=False,
                )
            )
            return 2
        except RuntimeError as error:
            print(json.dumps({"success": False, "error": str(error)}, ensure_ascii=False))
            return 2
        print(
            json.dumps(
                {
                    "success": result.success,
                    "artifacts": str(result.artifact_dir),
                    "workspace": str(result.workspace)
                    if args.keep_workspace
                    else None,
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0 if result.success else 1
    if args.command == "evaluate":
        current = CASE_ROOT / "skills/sqlite-schema-change-core/v1"
        report = evaluate_candidate(current, args.candidate)
        (args.candidate / "evaluation-report.json").write_text(
            json.dumps(report.to_dict(), ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        print(json.dumps(report.to_dict(), ensure_ascii=False, indent=2))
        return 0 if report.passed else 1
    if args.command == "evolve":
        output, report, execution = evolve_with_codex(
            CASE_ROOT / "skills/sqlite-schema-change-core/v1",
            args.traces,
            args.output,
            app_root=CASE_ROOT.parent,
            case_root=CASE_ROOT,
        )
        (output / "codex-events.json").write_text(
            json.dumps(execution, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        print(json.dumps(report.to_dict(), ensure_ascii=False, indent=2))
        return 0 if report.passed else 1
    if args.command == "promote":
        if not args.registry_copy.exists():
            args.registry_copy.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(CASE_ROOT / "skill-registry.json", args.registry_copy)
        promote_candidate(args.candidate, args.approved_by, args.registry_copy)
        print(args.registry_copy)
        return 0
    if args.command == "rollback":
        rollback_default(args.registry_copy, args.to_version, args.approved_by)
        print(args.registry_copy)
        return 0
    if args.command == "smoke":
        result = run_smoke()
        print(
            json.dumps(
                {"success": result.success, "artifacts": str(result.artifact_dir)},
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0 if result.success else 1
    return 2


def _context(model: str, references: list[str]) -> RoutingContext:
    parsed = tuple(_reference(value) for value in references)
    if not parsed:
        parsed = (DataReference("repository", "public"),)
    return RoutingContext(model=_model(model), referenced_data=parsed)


def _model(name: str) -> ModelProfile:
    if name == "external-commercial":
        return ModelProfile.external_commercial()
    return ModelProfile.internal_local()


def _reference(value: str) -> DataReference:
    try:
        name, classification = value.rsplit(":", 1)
    except ValueError as error:
        raise ValueError("reference must use NAME:CLASSIFICATION") from error
    if not name or classification not in CLASSIFICATION_LEVEL:
        raise ValueError(
            "classification must be public, internal, or confidential"
        )
    return DataReference(name, classification)


if __name__ == "__main__":
    raise SystemExit(main())
