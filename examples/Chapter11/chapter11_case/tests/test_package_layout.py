from chapter11_case.runtime_extension import ReconfigurationRequired
from chapter11_case.runtime_extension.router import ModelProfile, SkillRouter
from chapter11_case.skill_evolution.evaluation import evaluate_candidate
from chapter11_case.skill_evolution.trace_store import TraceStore


def test_section_packages_expose_runtime_and_evolution_modules():
    assert ModelProfile.external_commercial().id == "external-commercial"
    assert SkillRouter.__name__ == "SkillRouter"
    assert issubclass(ReconfigurationRequired, RuntimeError)
    assert TraceStore.__name__ == "TraceStore"
    assert callable(evaluate_candidate)
