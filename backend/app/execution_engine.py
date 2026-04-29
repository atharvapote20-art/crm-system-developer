from .schemas import ExecutionReport, OutputConfig


def _table_fields(config: OutputConfig) -> dict[str, set[str]]:
    return {str(t["name"]): set(t.get("columns", [])) for t in config.db_schema.tables}


def run_basic_runtime_adapter(config: OutputConfig) -> tuple[list[str], list[str], dict[str, dict[str, object]]]:
    passed: list[str] = []
    failed: list[str] = []
    registered_routes: dict[str, dict[str, object]] = {}
    tables = _table_fields(config)

    for endpoint in config.api_schema.endpoints:
        path = str(endpoint.get("path", ""))
        method = str(endpoint.get("method", ""))
        permission = str(endpoint.get("permission", ""))
        key = f"{method} {path}"

        if not path.startswith("/api/"):
            failed.append(f"{key}: endpoint path must start with /api/")
            continue

        entity = path.replace("/api/", "", 1)
        if entity not in tables:
            failed.append(f"{key}: entity '{entity}' not found in db_schema.tables")
            continue

        request_fields = set(endpoint.get("request_fields", []))
        response_fields = set(endpoint.get("response_fields", []))
        entity_fields = tables[entity]

        if not request_fields.issubset(entity_fields):
            failed.append(f"{key}: request_fields are not a subset of DB columns")
        else:
            passed.append(f"{key}: request_fields mapped to DB columns")

        if not response_fields.issubset(entity_fields):
            failed.append(f"{key}: response_fields are not a subset of DB columns")
        else:
            passed.append(f"{key}: response_fields mapped to DB columns")

        if not permission:
            failed.append(f"{key}: missing endpoint permission")
        else:
            passed.append(f"{key}: permission declared as '{permission}'")

        if key not in registered_routes:
            registered_routes[key] = {
                "path": path,
                "method": method,
                "entity": entity,
                "request_fields": sorted(request_fields),
                "response_fields": sorted(response_fields),
                "permission": permission,
            }

    passed.append(f"Registered routes: {len(registered_routes)}")
    return passed, failed, registered_routes


def run_execution_simulator(config: OutputConfig, runtime_routes: dict[str, dict[str, object]]) -> tuple[list[str], list[str]]:
    traces: list[str] = []
    failed: list[str] = []
    tables = _table_fields(config)

    # Build permission ownership map.
    role_permissions = config.auth_rules.roles
    declared_permissions = set()
    for perms in role_permissions.values():
        declared_permissions.update(perms)

    for route_key, route in runtime_routes.items():
        entity = str(route["entity"])
        permission = str(route["permission"])
        request_fields = set(route["request_fields"])  # type: ignore[arg-type]
        response_fields = set(route["response_fields"])  # type: ignore[arg-type]
        db_fields = tables.get(entity, set())

        # CRUD simulation: ensure route can read/write entity fields.
        if request_fields and not request_fields.issubset(db_fields):
            failed.append(f"{route_key}: simulator write check failed")
            continue
        if response_fields and not response_fields.issubset(db_fields):
            failed.append(f"{route_key}: simulator read check failed")
            continue
        traces.append(f"{route_key}: CRUD field simulation passed")

        # Auth resolution simulation.
        permission_resolves = permission in declared_permissions or "*" in declared_permissions
        if not permission_resolves:
            failed.append(f"{route_key}: permission '{permission}' not resolved by any role")
        else:
            traces.append(f"{route_key}: auth simulation passed for '{permission}'")

        # UI linkage simulation: at least one page for entity and page fields backed by API/DB.
        entity_page_candidates = [p for p in config.ui_schema.pages if str(p.get("name", "")).startswith(f"{entity}_")]
        if not entity_page_candidates and entity != "dashboard_widgets":
            failed.append(f"{route_key}: no UI page found for entity '{entity}'")
        else:
            traces.append(f"{route_key}: UI page binding found")

    # Global UI->API/DB simulation.
    api_fields = {
        field
        for endpoint in config.api_schema.endpoints
        for field in (endpoint.get("request_fields", []) + endpoint.get("response_fields", []))
    }
    for page in config.ui_schema.pages:
        name = str(page.get("name", ""))
        for field in page.get("fields", []):
            if field not in api_fields:
                failed.append(f"UI page '{name}': field '{field}' missing in API contract")
                break
        else:
            traces.append(f"UI page '{name}': UI/API simulation passed")

    return traces, failed


def run_execution_awareness(config: OutputConfig) -> ExecutionReport:
    adapter_passed, adapter_failed, runtime_routes = run_basic_runtime_adapter(config)
    simulator_traces, simulator_failed = run_execution_simulator(config, runtime_routes)

    failed_checks = adapter_failed + simulator_failed
    executable = len(failed_checks) == 0

    return ExecutionReport(
        executable=executable,
        adapter_checks_passed=adapter_passed,
        simulator_traces=simulator_traces,
        failed_checks=failed_checks,
    )
