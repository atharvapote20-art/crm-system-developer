from collections import Counter
from statistics import mean
from time import perf_counter
from typing import Any

from .evaluation_dataset import EVALUATION_DATASET
from .execution_engine import run_execution_awareness
from .pipeline import input_processing_layer
from .repair_engine import generate_and_repair


def _percentile(values: list[float], p: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    idx = int(round((len(ordered) - 1) * p))
    return ordered[idx]


def run_evaluation(allow_assumptions: bool = True) -> dict[str, Any]:
    total = len(EVALUATION_DATASET)
    successes = 0
    retries_total = 0
    failure_types: Counter[str] = Counter()
    latency_ms_values: list[float] = []
    details: list[dict[str, Any]] = []

    for case in EVALUATION_DATASET:
        started = perf_counter()
        prompt = case["prompt"]

        clean_prompt = input_processing_layer(prompt)
        final_config = generate_and_repair(clean_prompt)
        execution_report = run_execution_awareness(final_config)
        final_config.execution_report = execution_report

        latency_ms = (perf_counter() - started) * 1000.0
        latency_ms_values.append(latency_ms)
        retries_total += final_config.repair_report.retries

        case_success = True
        case_failures: list[str] = []

        if final_config.intent_ir.ambiguities and not allow_assumptions:
            case_success = False
            case_failures.append("clarification_required")

        if not final_config.consistency_report.valid:
            case_success = False
            for issue in final_config.repair_report.unresolved_issues:
                case_failures.append(issue.code)

        if not final_config.execution_report.executable:
            case_success = False
            case_failures.append("execution_failed")

        if case_success:
            successes += 1
        else:
            for ft in case_failures or ["unknown_failure"]:
                failure_types[ft] += 1

        details.append(
            {
                "id": case["id"],
                "kind": case["kind"],
                "success": case_success,
                "latency_ms": round(latency_ms, 2),
                "retries": final_config.repair_report.retries,
                "failure_types": case_failures,
            }
        )

    return {
        "dataset_summary": {
            "total_prompts": total,
            "real_prompts": 10,
            "edge_prompts": 10,
        },
        "metrics": {
            "success_rate": round(successes / total, 4) if total else 0.0,
            "retries_per_request": round(retries_total / total, 4) if total else 0.0,
            "failure_types": dict(failure_types),
            "avg_latency_ms": round(mean(latency_ms_values), 2) if latency_ms_values else 0.0,
            "p95_latency_ms": round(_percentile(latency_ms_values, 0.95), 2) if latency_ms_values else 0.0,
        },
        "details": details,
    }
