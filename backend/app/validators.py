from .schemas import OutputConfig, ValidationIssue


def _issue(code: str, stage: str, message: str, field_path: str = "") -> ValidationIssue:
    return ValidationIssue(code=code, stage=stage, message=message, field_path=field_path)


def _extract_entity_from_permission(permission: str) -> str:
    if ":" not in permission:
        return permission
    return permission.split(":", 1)[0]


def validate_output_config(config: OutputConfig) -> list[ValidationIssue]:
    issues: list[ValidationIssue] = []

    if not config.system_design.entities:
        issues.append(_issue("missing_key", "system_design", "No entities found in system design", "system_design.entities"))
    if not config.db_schema.tables:
        issues.append(_issue("missing_key", "db_schema", "No DB tables generated", "db_schema.tables"))
    if not config.api_schema.endpoints:
        issues.append(_issue("missing_key", "api_schema", "No API endpoints generated", "api_schema.endpoints"))
    if not config.ui_schema.pages:
        issues.append(_issue("missing_key", "ui_schema", "No UI pages generated", "ui_schema.pages"))

    # Detect hallucinated/unknown object keys in nested dictionaries.
    entity_allowed = {"name", "fields"}
    table_allowed = {"name", "columns"}
    endpoint_allowed = {"path", "method", "request_fields", "response_fields", "permission"}
    page_allowed = {"name", "components", "fields"}

    for idx, entity in enumerate(config.system_design.entities):
        unknown = set(entity.keys()) - entity_allowed
        if unknown:
            issues.append(
                _issue(
                    "hallucinated_field",
                    "system_design",
                    f"Unexpected keys in entity definition: {sorted(unknown)}",
                    f"system_design.entities[{idx}]",
                )
            )
    for idx, table in enumerate(config.db_schema.tables):
        unknown = set(table.keys()) - table_allowed
        if unknown:
            issues.append(_issue("hallucinated_field", "db_schema", f"Unexpected table keys: {sorted(unknown)}", f"db_schema.tables[{idx}]"))
    for idx, endpoint in enumerate(config.api_schema.endpoints):
        unknown = set(endpoint.keys()) - endpoint_allowed
        if unknown:
            issues.append(
                _issue(
                    "hallucinated_field",
                    "api_schema",
                    f"Unexpected endpoint keys: {sorted(unknown)}",
                    f"api_schema.endpoints[{idx}]",
                )
            )
    for idx, page in enumerate(config.ui_schema.pages):
        unknown = set(page.keys()) - page_allowed
        if unknown:
            issues.append(_issue("hallucinated_field", "ui_schema", f"Unexpected page keys: {sorted(unknown)}", f"ui_schema.pages[{idx}]"))

    db_fields = {field for table in config.db_schema.tables for field in table.get("columns", [])}
    api_fields = {
        field
        for endpoint in config.api_schema.endpoints
        for field in (endpoint.get("request_fields", []) + endpoint.get("response_fields", []))
    }
    ui_fields = {field for page in config.ui_schema.pages for field in page.get("fields", [])}

    for field in api_fields:
        if field not in db_fields:
            issues.append(_issue("schema_mismatch", "api_schema", f"API field '{field}' missing in DB schema", "api_schema.endpoints"))
    for field in ui_fields:
        if field not in api_fields:
            issues.append(_issue("schema_mismatch", "ui_schema", f"UI field '{field}' missing in API schema", "ui_schema.pages"))

    table_names = {str(t.get("name")) for t in config.db_schema.tables}
    for endpoint in config.api_schema.endpoints:
        path = str(endpoint.get("path", ""))
        if not path.startswith("/api/"):
            issues.append(_issue("schema_mismatch", "api_schema", f"Invalid endpoint path '{path}'", "api_schema.endpoints"))
            continue
        entity_name = path.replace("/api/", "", 1)
        if entity_name not in table_names:
            issues.append(
                _issue(
                    "schema_mismatch",
                    "api_schema",
                    f"Endpoint entity '{entity_name}' not found in DB tables",
                    "api_schema.endpoints",
                )
            )

    if config.intent_ir.premium_features and not config.business_rules.premium_gates.get("premium"):
        issues.append(
            _issue(
                "logical_inconsistency",
                "business_rules",
                "Premium features detected but premium gate is empty",
                "business_rules.premium_gates.premium",
            )
        )

    for role, permissions in config.auth_rules.roles.items():
        if not permissions:
            issues.append(_issue("logical_inconsistency", "auth_rules", f"Role '{role}' has no permissions", f"auth_rules.roles.{role}"))
        for perm in permissions:
            if perm == "*":
                continue
            entity = _extract_entity_from_permission(perm)
            if entity not in table_names:
                issues.append(
                    _issue(
                        "logical_inconsistency",
                        "auth_rules",
                        f"Permission '{perm}' references unknown entity '{entity}'",
                        f"auth_rules.roles.{role}",
                    )
                )

    # Deduplicate near-identical issues.
    dedup: dict[tuple[str, str, str, str], ValidationIssue] = {}
    for item in issues:
        dedup[(item.code, item.stage, item.message, item.field_path)] = item
    return list(dedup.values())
