from typing import Any

from .evaluator import run_evaluation
from .repair_benchmark import run_repair_benchmark
from .reliability_suite import run_reliability_suite


def run_quality_gate() -> dict[str, Any]:
    evaluation = run_evaluation(allow_assumptions=True)
    evaluation_strict = run_evaluation(allow_assumptions=False)
    repair = run_repair_benchmark()
    reliability = run_reliability_suite(load_iterations=50)

    success_rate = evaluation["metrics"]["success_rate"]
    strict_success_rate = evaluation_strict["metrics"]["success_rate"]
    repair_recovery_rate = repair["summary"]["recovery_rate"]
    load_failure_rate = reliability["load"]["failure_rate"]
    load_p95 = reliability["load"]["p95_latency_ms"]
    adversarial_pass_ratio = (
        reliability["adversarial"]["passed"] / reliability["adversarial"]["total"]
        if reliability["adversarial"]["total"]
        else 0.0
    )

    thresholds = {
        "success_rate_min": 0.85,
        "strict_success_rate_min": 0.7,
        "repair_recovery_rate_min": 0.75,
        "load_failure_rate_max": 0.05,
        "load_p95_latency_ms_max": 250.0,
        "adversarial_pass_ratio_min": 0.25,
    }

    checks = [
        ("success_rate", success_rate >= thresholds["success_rate_min"], success_rate, thresholds["success_rate_min"]),
        (
            "strict_success_rate",
            strict_success_rate >= thresholds["strict_success_rate_min"],
            strict_success_rate,
            thresholds["strict_success_rate_min"],
        ),
        (
            "repair_recovery_rate",
            repair_recovery_rate >= thresholds["repair_recovery_rate_min"],
            repair_recovery_rate,
            thresholds["repair_recovery_rate_min"],
        ),
        (
            "load_failure_rate",
            load_failure_rate <= thresholds["load_failure_rate_max"],
            load_failure_rate,
            thresholds["load_failure_rate_max"],
        ),
        (
            "load_p95_latency_ms",
            load_p95 <= thresholds["load_p95_latency_ms_max"],
            load_p95,
            thresholds["load_p95_latency_ms_max"],
        ),
        (
            "adversarial_pass_ratio",
            adversarial_pass_ratio >= thresholds["adversarial_pass_ratio_min"],
            adversarial_pass_ratio,
            thresholds["adversarial_pass_ratio_min"],
        ),
    ]

    failures = [
        {
            "metric": metric,
            "actual": actual,
            "threshold": threshold,
        }
        for metric, passed, actual, threshold in checks
        if not passed
    ]

    verdict = "PASS" if not failures else "FAIL"
    return {
        "verdict": verdict,
        "thresholds": thresholds,
        "failed_checks": failures,
        "summary": {
            "success_rate": success_rate,
            "strict_success_rate": strict_success_rate,
            "repair_recovery_rate": repair_recovery_rate,
            "load_failure_rate": load_failure_rate,
            "load_p95_latency_ms": load_p95,
            "adversarial_pass_ratio": round(adversarial_pass_ratio, 4),
        },
        "sources": {
            "evaluate": evaluation,
            "evaluate_strict": evaluation_strict,
            "evaluate_repair": repair,
            "reliability": reliability,
        },
    }
