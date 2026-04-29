from pydantic import BaseModel, Field
from typing import List, Dict, Any, Optional


class PromptInput(BaseModel):
    prompt: str = Field(min_length=1)
    allow_assumptions: bool = False


class IntentIR(BaseModel):
    features: List[str]
    entities: List[str]
    roles: List[str]
    premium_features: List[str]
    assumptions: List[str]
    ambiguities: List[str]


class SystemDesign(BaseModel):
    entities: List[Dict[str, List[str] | str]]
    flows: List[str]
    role_permissions: Dict[str, List[str]]


class UISchema(BaseModel):
    pages: List[Dict[str, List[str] | str]]


class APISchema(BaseModel):
    endpoints: List[Dict[str, List[str] | str]]


class DBSchema(BaseModel):
    tables: List[Dict[str, List[str] | str]]


class AuthRules(BaseModel):
    roles: Dict[str, List[str]]


class BusinessRules(BaseModel):
    premium_gates: Dict[str, List[str]]


class ConsistencyReport(BaseModel):
    valid: bool
    errors: List[str]


class ValidationIssue(BaseModel):
    code: str
    stage: str
    message: str
    field_path: str = ""


class RepairAction(BaseModel):
    action: str
    target_sections: List[str]
    reason: str


class RepairReport(BaseModel):
    attempted: bool
    retries: int
    actions: List[RepairAction]
    unresolved_issues: List[ValidationIssue]


class ExecutionReport(BaseModel):
    executable: bool
    adapter_checks_passed: List[str]
    simulator_traces: List[str]
    failed_checks: List[str]


class GenerationMeta(BaseModel):
    mode: str
    source: str
    llm_model: str = ""
    fallback_reason: str = ""


class OutputConfig(BaseModel):
    intent_ir: IntentIR
    system_design: SystemDesign
    ui_schema: UISchema
    api_schema: APISchema
    db_schema: DBSchema
    auth_rules: AuthRules
    business_rules: BusinessRules
    consistency_report: ConsistencyReport
    repair_report: RepairReport
    execution_report: ExecutionReport
    generation_meta: GenerationMeta


class DemoLoginRequest(BaseModel):
    role: str
    plan: str = "free"


class UserInfo(BaseModel):
    role: str
    plan: str


class DemoLoginResponse(BaseModel):
    token: str
    user: UserInfo


class RuntimeStartRequest(BaseModel):
    config: OutputConfig


class RuntimeStartResponse(BaseModel):
    runtime_id: str


class RuntimePageResponse(BaseModel):
    page_name: str
    entity: str
    locked: bool
    fields: List[str] = []
    rows: List[Dict[str, Any]] = []
    kpis: List[Dict[str, Any]] = []
    chart: Dict[str, Any] = {}
    last_refreshed_at: str


class RuntimeError(BaseModel):
    error: str
    reason: str
