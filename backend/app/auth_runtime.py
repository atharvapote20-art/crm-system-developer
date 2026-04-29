import hashlib
import secrets
import time
from typing import Dict

from fastapi import APIRouter, Depends, Header, HTTPException

from .schemas import (
    DemoLoginRequest,
    DemoLoginResponse,
    RuntimePageResponse,
    RuntimeStartRequest,
    RuntimeStartResponse,
    RuntimeError,
    UserInfo,
    OutputConfig,
)

router = APIRouter()

TOKEN_STORE: Dict[str, UserInfo] = {}
RUNTIME_STORE: Dict[str, OutputConfig] = {}


def _now_iso() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def _parse_bearer(token_header: str | None) -> str | None:
    if not token_header:
        return None
    parts = token_header.split(" ")
    if len(parts) == 2 and parts[0].lower() == "bearer":
        return parts[1]
    return None


def _get_user(authorization: str | None = Header(default=None)) -> UserInfo:
    token = _parse_bearer(authorization)
    if not token or token not in TOKEN_STORE:
        raise HTTPException(status_code=401, detail=RuntimeError(error="unauthorized", reason="Missing or invalid token").model_dump())
    return TOKEN_STORE[token]


def _role_allows(config: OutputConfig, role: str, entity: str, action: str) -> bool:
    perms = config.auth_rules.roles.get(role, [])
    if not perms:
        return False
    if "*" in perms:
        return True
    if action == "read":
        # In our generated configs, roles sometimes only receive :write.
        # Treat write permission as sufficient for read in the demo runtime.
        if f"{entity}:write" in perms:
            return True
    perm = f"{entity}:{action}"
    return perm in perms


def _page_entity(page_name: str) -> str:
    if page_name == "dashboard_home":
        return "dashboard_widgets"
    if page_name.endswith("_list"):
        return page_name.replace("_list", "")
    return page_name


def _requires_premium_for_dashboard(config: OutputConfig) -> bool:
    premium_list = config.business_rules.premium_gates.get("premium", [])
    return len(premium_list) > 0


def _seed(runtime_id: str, entity: str, tick: int) -> int:
    h = hashlib.sha256(f"{runtime_id}|{entity}|{tick}".encode("utf-8")).hexdigest()
    return int(h[:12], 16)


def _generate_table_rows(fields: list[str], runtime_id: str, entity: str, tick: int) -> list[Dict[str, object]]:
    base_seed = _seed(runtime_id, entity, tick)
    rows: list[Dict[str, object]] = []
    row_count = 6

    for i in range(row_count):
        row_seed = (base_seed + i * 9973) % 10_000_000
        row: Dict[str, object] = {}
        for f in fields:
            if f == "id":
                row[f] = f"row_{row_seed:x}"
            elif f in {"name", "title", "type"}:
                row[f] = f"{entity.capitalize()} {i + 1}"
            elif f in {"email"}:
                row[f] = f"user{i + 1}@{entity}.crm"
            elif f in {"phone"}:
                row[f] = f"+1-555-{(row_seed % 9000) + 1000}"
            elif f in {"value", "amount"}:
                row[f] = (row_seed % 90000) + 1000
            elif f in {"stage", "status"}:
                row[f] = ["new", "qualified", "proposal", "won"][i % 4]
            elif f in {"plan", "currency"}:
                row[f] = ["free", "premium"][i % 2]
            else:
                row[f] = f"{f}_{(row_seed % 1000) + 1}"
        rows.append(row)
    return rows


def _generate_dashboard(runtime_id: str, config: OutputConfig, role: str, tick: int) -> tuple[list[dict], dict]:
    # KPIs are computed from entity presence (data feels "engineered" not random).
    entity_names = {str(t["name"]) for t in config.db_schema.tables}
    base = _seed(runtime_id, "dashboard_widgets", tick)

    def kpi(label: str, value: int) -> dict:
        return {"label": label, "value": value}

    contacts_count = ((base % 900) + 100) if "contacts" in entity_names else (base % 500)
    deals_count = ((base % 1200) + 120) if "deals" in entity_names else (base % 600)
    tasks_count = ((base % 800) + 80) if "tasks" in entity_names else (base % 400)

    kpis = [
        kpi("Contacts", contacts_count),
        kpi("Deals", deals_count),
        kpi("Active Tasks", tasks_count),
    ]

    # Simple deterministic series (12 points).
    values: list[int] = []
    labels: list[str] = []
    for idx in range(12):
        v = (base + idx * 1337) % 10_000
        values.append(v)
        labels.append(f"W{idx + 1}")

    return kpis, {"labels": labels, "values": values}


@router.post("/auth/demo-login", response_model=DemoLoginResponse)
def demo_login(payload: DemoLoginRequest):
    token = secrets.token_urlsafe(32)
    user = UserInfo(role=payload.role, plan=payload.plan)
    TOKEN_STORE[token] = user
    return DemoLoginResponse(token=token, user=user)


@router.get("/auth/me", response_model=UserInfo)
def me(user: UserInfo = Depends(_get_user)):
    return user


@router.post("/runtime/start", response_model=RuntimeStartResponse)
def runtime_start(payload: RuntimeStartRequest, _user: UserInfo = Depends(_get_user)):
    runtime_id = secrets.token_urlsafe(16)
    RUNTIME_STORE[runtime_id] = payload.config
    return RuntimeStartResponse(runtime_id=runtime_id)


@router.get("/runtime/page/{runtime_id}/{page_name}", response_model=RuntimePageResponse)
def runtime_page(runtime_id: str, page_name: str, user: UserInfo = Depends(_get_user)):
    if runtime_id not in RUNTIME_STORE:
        raise HTTPException(status_code=404, detail=RuntimeError(error="not_found", reason="Unknown runtime_id").model_dump())

    config = RUNTIME_STORE[runtime_id]
    entity = _page_entity(page_name)

    tick = int(time.time() // 10)

    # Dashboard gating
    if page_name == "dashboard_home":
        can_access = _role_allows(config, user.role, "dashboard_widgets", "read")
        requires_premium = _requires_premium_for_dashboard(config)
        premium_ok = user.plan.lower() == "premium"
        locked = not (can_access and (premium_ok or not requires_premium))

        if locked:
            return RuntimePageResponse(
                page_name=page_name,
                entity=entity,
                locked=True,
                fields=["title", "type"],
                rows=[],
                kpis=[],
                chart={},
                last_refreshed_at=_now_iso(),
            )

        kpis, chart = _generate_dashboard(runtime_id, config, user.role, tick)
        return RuntimePageResponse(
            page_name=page_name,
            entity=entity,
            locked=False,
            fields=["title", "type"],
            rows=[],
            kpis=kpis,
            chart=chart,
            last_refreshed_at=_now_iso(),
        )

    # Table/list pages gating
    can_access = _role_allows(config, user.role, entity, "read")
    if not can_access:
        return RuntimePageResponse(
            page_name=page_name,
            entity=entity,
            locked=True,
            fields=[],
            rows=[],
            kpis=[],
            chart={},
            last_refreshed_at=_now_iso(),
        )

    # Find UI page fields
    page_def = None
    for p in config.ui_schema.pages:
        if str(p.get("name")) == page_name:
            page_def = p
            break
    if not page_def:
        raise HTTPException(status_code=404, detail=RuntimeError(error="not_found", reason="Unknown page in config").model_dump())

    fields = [str(f) for f in page_def.get("fields", [])]
    rows = _generate_table_rows(fields, runtime_id, entity, tick)

    return RuntimePageResponse(
        page_name=page_name,
        entity=entity,
        locked=False,
        fields=fields,
        rows=rows,
        kpis=[],
        chart={},
        last_refreshed_at=_now_iso(),
    )

