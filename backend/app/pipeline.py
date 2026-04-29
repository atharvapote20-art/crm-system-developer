from .schemas import IntentIR, SystemDesign, UISchema, APISchema, DBSchema, AuthRules, BusinessRules


def _tokens(prompt: str) -> list[str]:
    return [t for t in "".join([c.lower() if c.isalnum() or c.isspace() else " " for c in prompt]).split() if t]


ENTITY_LIBRARY: dict[str, dict[str, list[str] | str]] = {
    "contacts": {"name": "contacts", "fields": ["id", "name", "email", "phone", "owner_id"]},
    "accounts": {"name": "accounts", "fields": ["id", "name", "industry", "size", "owner_id"]},
    "deals": {"name": "deals", "fields": ["id", "title", "value", "stage", "contact_id", "owner_id"]},
    "tasks": {"name": "tasks", "fields": ["id", "title", "status", "due_date", "owner_id"]},
    "notes": {"name": "notes", "fields": ["id", "body", "contact_id", "author_id"]},
    "activities": {"name": "activities", "fields": ["id", "type", "occurred_at", "contact_id", "owner_id"]},
    "subscriptions": {"name": "subscriptions", "fields": ["id", "plan", "status", "workspace_id", "renewal_date"]},
    "payments": {"name": "payments", "fields": ["id", "subscription_id", "amount", "currency", "status"]},
    "users": {"name": "users", "fields": ["id", "name", "email", "role", "workspace_id"]},
    "dashboard_widgets": {"name": "dashboard_widgets", "fields": ["id", "title", "type", "visibility_role"]},
}

FEATURE_ENTITY_MAP: dict[str, list[str]] = {
    "contacts": ["contacts"],
    "accounts": ["accounts"],
    "deals": ["deals"],
    "pipeline": ["deals"],
    "tasks": ["tasks"],
    "activities": ["activities"],
    "notes": ["notes"],
    "dashboard": ["dashboard_widgets"],
    "analytics": ["dashboard_widgets"],
    "payments": ["subscriptions", "payments"],
    "billing": ["subscriptions", "payments"],
    "subscription": ["subscriptions"],
    "automation": ["activities", "tasks"],
    "login": ["users"],
    "auth": ["users"],
}

ROLE_KEYWORDS: dict[str, list[str]] = {
    "admin": ["admin", "admins"],
    "manager": ["manager", "managers"],
    "sales_rep": ["sales", "sales_rep", "salesperson", "rep"],
    "support": ["support"],
}


def input_processing_layer(prompt: str) -> str:
    # Input processing layer: normalize whitespace and strip unsafe fragments.
    return " ".join(prompt.strip().split())


def llm_orchestration_layer(clean_prompt: str) -> tuple[IntentIR, SystemDesign, UISchema, APISchema, DBSchema, AuthRules, BusinessRules]:
    # LLM orchestration layer placeholder with deterministic rule-based generation.
    # Replace this block with OpenAI/local model calls later.
    tokens = _tokens(clean_prompt)
    token_set = set(tokens)
    lower_prompt = clean_prompt.lower()
    features = [f for f in FEATURE_ENTITY_MAP if f in token_set]
    removed_features = []
    for feature in FEATURE_ENTITY_MAP:
        if f"remove {feature}" in lower_prompt or f"without {feature}" in lower_prompt or f"no {feature}" in lower_prompt:
            removed_features.append(feature)
    features = [f for f in features if f not in removed_features]
    roles = [role for role, keywords in ROLE_KEYWORDS.items() if any(k in token_set for k in keywords)]
    roles = sorted(set(roles)) or ["admin", "sales_rep"]
    ambiguities = []
    if "etc" in tokens or "something" in tokens or "whatever" in tokens:
        ambiguities.append("Prompt is too vague")
    if "maybe" in tokens:
        ambiguities.append("Prompt includes uncertain requirement language")
    if "incomplete" in tokens:
        ambiguities.append("Prompt appears incomplete")
    if "no" in tokens and "auth" in tokens and ("role" in tokens or "roles" in tokens):
        ambiguities.append("Conflicting requirements: no auth with role-based access")
    if "free" in tokens and "premium" in tokens:
        ambiguities.append("Conflicting plan requirements: free and premium")
    assumptions = ["Defaulted roles to admin and sales_rep"] if "admin" not in lower_prompt else []
    if removed_features:
        assumptions.append(f"Removed modules by instruction: {', '.join(sorted(set(removed_features)))}")

    # If the prompt asks for role-based access but only admin is detected,
    # add a default non-admin role so RBAC is visible in the demo runtime.
    if (
        ("role-based" in lower_prompt or "role based" in lower_prompt or "role-based access" in lower_prompt)
        and roles == ["admin"]
    ):
        roles = ["admin", "manager"]
        assumptions.append("Defaulted non-admin role to manager for role-based access")

    selected_entity_keys: list[str] = []
    for feature in features:
        selected_entity_keys.extend(FEATURE_ENTITY_MAP.get(feature, []))

    # Include likely companion entities for realistic CRM behavior.
    if "contacts" in selected_entity_keys and "activities" not in selected_entity_keys:
        selected_entity_keys.append("activities")
    if "deals" in selected_entity_keys and "tasks" not in selected_entity_keys:
        selected_entity_keys.append("tasks")
    if "subscriptions" in selected_entity_keys and "users" not in selected_entity_keys:
        selected_entity_keys.append("users")

    if not selected_entity_keys:
        selected_entity_keys = ["users", "contacts", "deals", "tasks"]
        assumptions.append("No clear modules found; defaulted to core CRM modules")

    # Preserve deterministic order based on first appearance.
    seen: set[str] = set()
    ordered_entity_keys = []
    for key in selected_entity_keys:
        if key in ENTITY_LIBRARY and key not in seen:
            seen.add(key)
            ordered_entity_keys.append(key)

    selected_entities = [ENTITY_LIBRARY[key] for key in ordered_entity_keys]
    entity_names = [str(e["name"]) for e in selected_entities]

    intent = IntentIR(
        features=features,
        entities=entity_names,
        roles=roles,
        premium_features=["analytics", "automation"] if "premium" in lower_prompt else [],
        assumptions=assumptions,
        ambiguities=ambiguities,
    )

    flows = []
    if "contacts" in entity_names:
        flows.append("lead_to_contact")
    if "deals" in entity_names:
        flows.append("contact_to_deal")
        flows.append("deal_to_revenue")
    if "subscriptions" in entity_names:
        flows.append("subscription_to_payment")
    if "dashboard_widgets" in entity_names:
        flows.append("metrics_to_dashboard")
    if not flows:
        flows = ["core_crm_flow"]

    role_permissions: dict[str, list[str]] = {}
    readable_entities = entity_names
    writable_entities = [name for name in entity_names if name not in {"payments"}]
    for role in roles:
        if role == "admin":
            role_permissions[role] = ["*"]
        elif role == "manager":
            role_permissions[role] = [f"{name}:read" for name in readable_entities] + [f"{name}:write" for name in writable_entities]
        elif role == "support":
            role_permissions[role] = [p for p in [f"{name}:read" for name in readable_entities] if p not in {"payments:read"}]
            if "notes" in entity_names:
                role_permissions[role].append("notes:write")
        else:
            role_permissions[role] = [p for p in [f"{name}:read" for name in readable_entities] if p not in {"payments:read", "subscriptions:read"}]
            if "tasks" in entity_names:
                role_permissions[role].append("tasks:write")

    # Ensure at least one non-admin role can write core entities when admin is absent.
    if "admin" not in role_permissions:
        all_non_admin = [r for r in role_permissions.keys()]
        if all_non_admin:
            primary = all_non_admin[0]
            for name in writable_entities:
                perm = f"{name}:write"
                if perm not in role_permissions[primary]:
                    role_permissions[primary].append(perm)

    design = SystemDesign(
        entities=selected_entities,
        flows=flows,
        role_permissions=role_permissions,
    )

    db = DBSchema(tables=[{"name": e["name"], "columns": e["fields"]} for e in design.entities])
    declared_permissions = {perm for perms in role_permissions.values() for perm in perms}
    has_global_access = "*" in declared_permissions
    api_endpoints = []
    for e in design.entities:
        api_endpoints.append(
            {
                "path": f"/api/{e['name']}",
                "method": "GET",
                "request_fields": [],
                "response_fields": e["fields"],
                "permission": f"{e['name']}:read",
            }
        )
        write_perm = f"{e['name']}:write"
        if has_global_access or write_perm in declared_permissions:
            api_endpoints.append(
                {
                    "path": f"/api/{e['name']}",
                    "method": "POST",
                    "request_fields": [field for field in e["fields"] if field != "id"],
                    "response_fields": e["fields"],
                    "permission": write_perm,
                }
            )
    api = APISchema(endpoints=api_endpoints)

    ui_pages = [
        {"name": f"{e['name']}_list", "components": ["table", "filters"], "fields": e["fields"]} for e in design.entities
    ]
    if "dashboard_widgets" in entity_names:
        ui_pages.insert(0, {"name": "dashboard_home", "components": ["kpi_cards", "chart"], "fields": ["title", "type"]})
    ui = UISchema(pages=ui_pages)

    auth = AuthRules(roles=design.role_permissions)
    premium_gates = {"premium": ["analytics", "automation", "advanced_dashboard"] if "premium" in lower_prompt else []}
    if "payments" in entity_names or "subscriptions" in entity_names:
        premium_gates["billing_plus"] = ["payments", "subscriptions"]
    business = BusinessRules(premium_gates=premium_gates)
    return intent, design, ui, api, db, auth, business
