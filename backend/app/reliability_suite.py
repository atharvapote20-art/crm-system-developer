from statistics import mean
from time import perf_counter
from typing import Any

from .execution_engine import run_execution_awareness
from .repair_engine import generate_and_repair


ADVERSARIAL_PROMPTS = [
    "Build CRM etc maybe maybe",
    "No auth but role-based access for admin manager support",
    "Everything premium and free",
    "API without DB but with full CRUD",
]

LOAD_PROMPTS = [
    "CRM with contacts deals tasks",
    "CRM with subscriptions payments and admin",
    "CRM with dashboard analytics automation",
    "CRM with accounts contacts activities notes",
]


def _run_case(prompt: str, allow_ambiguous: bool = True) -> dict[str, Any]:
    started = perf_counter()
    out = generate_and_repair(prompt)
    out.execution_report = run_execution_awareness(out)
    latency_ms = (perf_counter() - started) * 1000
    ok = out.consistency_report.valid and out.execution_report.executable
    if out.intent_ir.ambiguities and not allow_ambiguous:
        ok = False
    failures = []
    if not out.consistency_report.valid:
        failures.append("validation_failed")
    if not out.execution_report.executable:
        failures.append("execution_failed")
    if out.intent_ir.ambiguities and not allow_ambiguous:
        failures.append("clarification_required")
    return {
        "ok": ok,
        "latency_ms": round(latency_ms, 3),
        "retries": out.repair_report.retries,
        "failure_types": failures,
    }


def run_reliability_suite(load_iterations: int = 50) -> dict[str, Any]:
    adversarial_results = [_run_case(p, allow_ambiguous=False) for p in ADVERSARIAL_PROMPTS]
    chaos_results = [_run_case(f"{p} ??? maybe") for p in LOAD_PROMPTS]

    load_latencies = []
    load_failures = 0
    load_retries = 0
    for i in range(load_iterations):
        prompt = LOAD_PROMPTS[i % len(LOAD_PROMPTS)]
        r = _run_case(prompt)
        load_latencies.append(r["latency_ms"])
        load_retries += r["retries"]
        if not r["ok"]:
            load_failures += 1

    return {
        "adversarial": {
            "total": len(adversarial_results),
            "passed": sum(1 for r in adversarial_results if r["ok"]),
            "results": adversarial_results,
        },
        "chaos": {
            "total": len(chaos_results),
            "passed": sum(1 for r in chaos_results if r["ok"]),
            "results": chaos_results,
        },
        "load": {
            "iterations": load_iterations,
            "failure_count": load_failures,
            "failure_rate": round(load_failures / load_iterations, 4) if load_iterations else 0.0,
            "avg_latency_ms": round(mean(load_latencies), 3) if load_latencies else 0.0,
            "p95_latency_ms": sorted(load_latencies)[int(0.95 * (len(load_latencies) - 1))] if load_latencies else 0.0,
            "retries_per_request": round(load_retries / load_iterations, 4) if load_iterations else 0.0,
        },
    }
