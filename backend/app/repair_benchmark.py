from copy import deepcopy
from typing import Any

from .execution_engine import run_execution_awareness
from .repair_engine import generate_and_repair, repair_existing_config


def _inject_failures(config_dict: dict[str, Any]) -> list[tuple[str, dict[str, Any]]]:
    variants: list[tuple[str, dict[str, Any]]] = []

    v1 = deepcopy(config_dict)
    v1["api_schema"]["endpoints"][0]["response_fields"].append("ghost_field")
    variants.append(("schema_mismatch_api_db", v1))

    v2 = deepcopy(config_dict)
    v2["ui_schema"]["pages"][0]["fields"].append("unknown_ui_field")
    variants.append(("schema_mismatch_ui_api", v2))

    v3 = deepcopy(config_dict)
    v3["auth_rules"]["roles"]["sales_rep"] = []
    variants.append(("logical_inconsistency_empty_permissions", v3))

    v4 = deepcopy(config_dict)
    del v4["db_schema"]["tables"]
    variants.append(("missing_key_db_tables", v4))

    v5 = deepcopy(config_dict)
    v5["system_design"]["entities"][0]["hallucinated_extra"] = "x"
    variants.append(("hallucinated_field", v5))

    return variants


def run_repair_benchmark() -> dict[str, Any]:
    prompt = "Build CRM with contacts deals tasks manager and premium analytics"
    base = generate_and_repair(prompt)
    base_dict = base.model_dump()
    variants = _inject_failures(base_dict)

    recovered = 0
    details = []
    retries_total = 0

    for name, corrupted_dict in variants:
        try:
            corrupted = base.__class__.model_validate(corrupted_dict)
            repaired = repair_existing_config(prompt, corrupted, max_retries=2)
            repaired.execution_report = run_execution_awareness(repaired)
            ok = repaired.consistency_report.valid and repaired.execution_report.executable
            if ok:
                recovered += 1
            retries_total += repaired.repair_report.retries
            details.append(
                {
                    "case": name,
                    "recovered": ok,
                    "retries": repaired.repair_report.retries,
                    "remaining_issues": [i.code for i in repaired.repair_report.unresolved_issues],
                }
            )
        except Exception as exc:
            details.append({"case": name, "recovered": False, "retries": 0, "error": str(exc)})

    total = len(variants)
    return {
        "summary": {
            "total_forced_failures": total,
            "recovered": recovered,
            "recovery_rate": round(recovered / total, 4) if total else 0.0,
            "avg_retries": round(retries_total / total, 4) if total else 0.0,
        },
        "details": details,
    }
