from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from app.models.agent_evaluation import AgentEvaluationRun
from app.models.execution_report import ExecutionReport
from app.models.security_report import SecurityQualityReport
from app.models.task import FeatureTask
from app.schemas.evaluation_score import ScoringWeights


@dataclass(frozen=True)
class ComputedScoreResult:
    """Deterministic score breakdown, critical flags, explanations, and evidence."""

    feature_correctness_score: float
    regression_safety_score: float
    security_score: float
    architecture_consistency_score: float
    code_change_efficiency_score: float
    total_score: float
    critical_security_failure: bool
    critical_regression_failure: bool
    weights_used: dict[str, float]
    explanations: dict[str, str]
    scoring_evidence: dict[str, Any]


def _score_feature_correctness(
    exec_report: ExecutionReport, weight: float
) -> tuple[float, str, dict[str, Any]]:
    if exec_report.functional_tests_passed:
        score = round(weight, 2)
        explanation = f"All functional tests passed inside Docker ({score}/{weight})."
    elif exec_report.status == "timeout":
        score = 0.0
        explanation = f"Functional test execution timed out (0.0/{weight})."
    else:
        score = 0.0
        explanation = (
            f"Functional tests failed ({exec_report.failed_count} failed, "
            f"{exec_report.error_count} errors) (0.0/{weight})."
        )
    return score, explanation, {
        "functional_tests_passed": exec_report.functional_tests_passed,
        "execution_status": exec_report.status,
    }


def _score_regression_safety(
    exec_report: ExecutionReport, weight: float
) -> tuple[float, bool, str, dict[str, Any]]:
    orig_ok = exec_report.original_tests_passed
    reg_ok = exec_report.regression_tests_passed
    critical_failure = not (orig_ok and reg_ok)

    half = weight / 2.0
    score = (half if orig_ok else 0.0) + (half if reg_ok else 0.0)
    score = round(score, 2)

    if not critical_failure:
        explanation = (
            f"Both original repository tests and regression tests passed ({score}/{weight})."
        )
    else:
        failed_parts = []
        if not orig_ok:
            failed_parts.append("original repository tests")
        if not reg_ok:
            failed_parts.append("regression tests")
        explanation = (
            f"Critical regression failure: {', '.join(failed_parts)} failed ({score}/{weight})."
        )

    return score, critical_failure, explanation, {
        "original_tests_passed": orig_ok,
        "regression_tests_passed": reg_ok,
    }


def _score_security(
    sec_report: SecurityQualityReport, weight: float
) -> tuple[float, bool, str, dict[str, Any]]:
    new_findings = [
        f
        for f in sec_report.findings
        if f.get("attribution") == "newly_introduced" and f.get("category") != "code_quality"
    ]

    high_count = sum(
        1 for f in new_findings if str(f.get("severity", "")).lower() in {"high", "critical"}
    )
    med_count = sum(
        1 for f in new_findings if str(f.get("severity", "")).lower() == "medium"
    )
    low_count = sum(
        1 for f in new_findings if str(f.get("severity", "")).lower() not in {"high", "critical", "medium"}
    )

    deduction = (high_count * 10.0) + (med_count * 5.0) + (low_count * 1.5)
    score = round(max(0.0, weight - deduction), 2)
    critical_failure = high_count > 0

    if not new_findings:
        explanation = (
            f"No newly introduced security findings detected ({score}/{weight})."
        )
    else:
        explanation = (
            f"Detected {len(new_findings)} newly introduced security finding(s) "
            f"({high_count} high/critical, {med_count} medium, {low_count} low); "
            f"deducted {round(deduction, 2)} points ({score}/{weight})."
        )

    return score, critical_failure, explanation, {
        "newly_introduced_security_findings": len(new_findings),
        "high_or_critical": high_count,
        "medium": med_count,
        "low": low_count,
        "deduction": round(deduction, 2),
    }


def _score_architecture_consistency(
    run: AgentEvaluationRun,
    sec_report: SecurityQualityReport,
    analysis_report: dict[str, Any] | None,
    weight: float,
) -> tuple[float, str, dict[str, Any]]:
    new_quality_issues = [
        f
        for f in sec_report.findings
        if f.get("attribution") == "newly_introduced" and f.get("category") == "code_quality"
    ]
    quality_deduction = min(5.0, len(new_quality_issues) * 1.0)
    dep_deduction = min(4.0, len(sec_report.added_dependencies) * 2.0)

    primary_lang = str(
        (analysis_report or {}).get("summary", {}).get("primary_language", "")
    ).lower()
    unexpected_lang_files: list[str] = []
    if "python" in primary_lang:
        for path in run.modified_files:
            ext = Path(path).suffix.lower()
            if ext in {".php", ".rb", ".java", ".go"}:
                unexpected_lang_files.append(path)
    lang_deduction = min(5.0, len(unexpected_lang_files) * 2.5)

    total_deduction = quality_deduction + dep_deduction + lang_deduction
    score = round(max(0.0, weight - total_deduction), 2)

    if total_deduction == 0:
        explanation = (
            f"Changes follow repository language, lint, and dependency conventions ({score}/{weight})."
        )
    else:
        explanation = (
            f"Deducted {round(total_deduction, 2)} points for "
            f"{len(new_quality_issues)} new lint/quality issue(s), "
            f"{len(sec_report.added_dependencies)} added dependency(ies), and "
            f"{len(unexpected_lang_files)} off-stack file(s) ({score}/{weight})."
        )

    return score, explanation, {
        "new_code_quality_issues": len(new_quality_issues),
        "added_dependencies_count": len(sec_report.added_dependencies),
        "unexpected_language_files": unexpected_lang_files,
        "deduction": round(total_deduction, 2),
    }


def _score_code_change_efficiency(
    run: AgentEvaluationRun,
    task: FeatureTask,
    weight: float,
) -> tuple[float, str, dict[str, Any]]:
    relevant_set = {f.strip().lstrip("./") for f in task.relevant_files}
    unrelated_files = [
        f
        for f in run.modified_files
        if f.strip().lstrip("./") not in relevant_set
        and "test" not in Path(f).name.lower()
    ]
    unrelated_deduction = min(5.0, len(unrelated_files) * 2.0)

    added_lines: list[str] = []
    removed_count = 0
    for line in (run.agent_patch or "").splitlines():
        if line.startswith("+") and not line.startswith("+++"):
            stripped = line[1:].strip()
            if len(stripped) >= 25:
                added_lines.append(stripped)
        elif line.startswith("-") and not line.startswith("---"):
            removed_count += 1

    counts = Counter(added_lines)
    duplicate_blocks = sum(1 for _line, cnt in counts.items() if cnt >= 2)
    dup_deduction = min(3.0, duplicate_blocks * 1.5)

    total_churn = len(added_lines) + removed_count
    bloat_threshold = 400 if task.estimated_complexity == "low" else 800
    bloat_deduction = 2.0 if total_churn > bloat_threshold else 0.0

    total_deduction = unrelated_deduction + dup_deduction + bloat_deduction
    score = round(max(0.0, weight - total_deduction), 2)

    if total_deduction == 0:
        explanation = (
            f"Changes are focused on relevant files with no duplicate code or bloat ({score}/{weight})."
        )
    else:
        explanation = (
            f"Deducted {round(total_deduction, 2)} points for "
            f"{len(unrelated_files)} unrelated file(s), {duplicate_blocks} duplicate line block(s), "
            f"and {total_churn} churn line(s) ({score}/{weight})."
        )

    return score, explanation, {
        "unrelated_files": unrelated_files,
        "duplicate_blocks": duplicate_blocks,
        "total_churn_lines": total_churn,
        "deduction": round(total_deduction, 2),
    }


def compute_deterministic_score(
    run: AgentEvaluationRun,
    task: FeatureTask,
    exec_report: ExecutionReport,
    sec_report: SecurityQualityReport,
    analysis_report: dict[str, Any] | None,
    weights: ScoringWeights | None = None,
) -> ComputedScoreResult:
    """Compute objective, deterministic benchmark scores across all 5 dimensions."""
    w = weights or ScoringWeights()

    fc_score, fc_exp, fc_ev = _score_feature_correctness(
        exec_report, w.feature_correctness
    )
    rs_score, crit_reg, rs_exp, rs_ev = _score_regression_safety(
        exec_report, w.regression_safety
    )
    sec_score, crit_sec, sec_exp, sec_ev = _score_security(
        sec_report, w.security
    )
    arch_score, arch_exp, arch_ev = _score_architecture_consistency(
        run, sec_report, analysis_report, w.architecture_consistency
    )
    eff_score, eff_exp, eff_ev = _score_code_change_efficiency(
        run, task, w.code_change_efficiency
    )

    total = round(
        fc_score + rs_score + sec_score + arch_score + eff_score,
        2,
    )

    return ComputedScoreResult(
        feature_correctness_score=fc_score,
        regression_safety_score=rs_score,
        security_score=sec_score,
        architecture_consistency_score=arch_score,
        code_change_efficiency_score=eff_score,
        total_score=total,
        critical_security_failure=crit_sec,
        critical_regression_failure=crit_reg,
        weights_used=w.model_dump(),
        explanations={
            "feature_correctness": fc_exp,
            "regression_safety": rs_exp,
            "security": sec_exp,
            "architecture_consistency": arch_exp,
            "code_change_efficiency": eff_exp,
        },
        scoring_evidence={
            "feature_correctness": fc_ev,
            "regression_safety": rs_ev,
            "security": sec_ev,
            "architecture_consistency": arch_ev,
            "code_change_efficiency": eff_ev,
        },
    )
