from typing import Iterable

from .orchestration import generate_components
from .schemas import ConsistencyReport, ExecutionReport, GenerationMeta, OutputConfig, RepairAction, RepairReport, ValidationIssue
from .validators import validate_output_config


def _build_output(
    intent,
    design,
    ui,
    api,
    db,
    auth,
    business,
    generation_meta: GenerationMeta | None = None,
    issues: list[ValidationIssue] | None = None,
    repair_report: RepairReport | None = None,
) -> OutputConfig:
    return OutputConfig(
        intent_ir=intent,
        system_design=design,
        ui_schema=ui,
        api_schema=api,
        db_schema=db,
        auth_rules=auth,
        business_rules=business,
        consistency_report=ConsistencyReport(valid=not issues, errors=[i.message for i in issues or []]),
        repair_report=repair_report
        or RepairReport(
            attempted=False,
            retries=0,
            actions=[],
            unresolved_issues=[],
        ),
        execution_report=ExecutionReport(
            executable=False,
            adapter_checks_passed=[],
            simulator_traces=[],
            failed_checks=[],
        ),
        generation_meta=generation_meta or GenerationMeta(mode="deterministic", source="rule_engine"),
    )


def _sections_from_issues(issues: Iterable[ValidationIssue]) -> set[str]:
    sections: set[str] = set()
    for issue in issues:
        if issue.code in {"missing_key", "schema_mismatch"}:
            sections.update({"ui_schema", "api_schema", "db_schema"})
        if issue.code == "hallucinated_field":
            sections.add(issue.stage)
        if issue.code == "logical_inconsistency":
            sections.update({"auth_rules", "business_rules"})
    return sections or {"ui_schema", "api_schema", "db_schema", "auth_rules", "business_rules"}


def _apply_targeted_regeneration(clean_prompt: str, current: OutputConfig, sections: set[str]) -> OutputConfig:
    # Re-run orchestration but only replace affected sections.
    intent, design, ui, api, db, auth, business, meta = generate_components(clean_prompt)
    updated = current.model_copy(deep=True)

    if "intent_ir" in sections:
        updated.intent_ir = intent
    if "system_design" in sections:
        updated.system_design = design
    if "ui_schema" in sections:
        updated.ui_schema = ui
    if "api_schema" in sections:
        updated.api_schema = api
    if "db_schema" in sections:
        updated.db_schema = db
    if "auth_rules" in sections:
        updated.auth_rules = auth
    if "business_rules" in sections:
        updated.business_rules = business
    updated.generation_meta = meta
    return updated


def _repair_loop(clean_prompt: str, working: OutputConfig, max_retries: int = 2) -> OutputConfig:
    issues = validate_output_config(working)

    if not issues:
        working.consistency_report = ConsistencyReport(valid=True, errors=[])
        return working

    actions: list[RepairAction] = []
    retries = 0

    while issues and retries < max_retries:
        retries += 1
        target_sections = sorted(_sections_from_issues(issues))
        actions.append(
            RepairAction(
                action="targeted_regeneration",
                target_sections=target_sections,
                reason=f"Attempt {retries}: repairing {len(issues)} issue(s)",
            )
        )
        working = _apply_targeted_regeneration(clean_prompt, working, set(target_sections))
        issues = validate_output_config(working)

    working.consistency_report = ConsistencyReport(valid=not issues, errors=[i.message for i in issues])
    working.repair_report = RepairReport(
        attempted=True,
        retries=retries,
        actions=actions,
        unresolved_issues=issues,
    )
    return working


def generate_and_repair(clean_prompt: str, max_retries: int = 2) -> OutputConfig:
    intent, design, ui, api, db, auth, business, meta = generate_components(clean_prompt)
    working = _build_output(intent, design, ui, api, db, auth, business, generation_meta=meta)
    return _repair_loop(clean_prompt, working, max_retries=max_retries)


def repair_existing_config(clean_prompt: str, corrupted: OutputConfig, max_retries: int = 2) -> OutputConfig:
    working = corrupted.model_copy(deep=True)
    return _repair_loop(clean_prompt, working, max_retries=max_retries)
