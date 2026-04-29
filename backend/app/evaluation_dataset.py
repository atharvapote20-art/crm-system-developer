from typing import TypedDict, Literal


PromptKind = Literal["real", "edge"]


class EvalCase(TypedDict):
    id: str
    kind: PromptKind
    prompt: str


EVALUATION_DATASET: list[EvalCase] = [
    {"id": "real_01", "kind": "real", "prompt": "Build CRM with contacts, deals, dashboard, and admin analytics."},
    {"id": "real_02", "kind": "real", "prompt": "CRM for sales team with accounts, contacts, tasks, and manager role."},
    {"id": "real_03", "kind": "real", "prompt": "Create CRM with pipeline, notes, activities, and support role."},
    {"id": "real_04", "kind": "real", "prompt": "Need CRM with billing, payments, subscriptions, and premium plan."},
    {"id": "real_05", "kind": "real", "prompt": "Build CRM with login, contacts, automation, and analytics."},
    {"id": "real_06", "kind": "real", "prompt": "Sales CRM with contacts, deals, tasks, and admin manager controls."},
    {"id": "real_07", "kind": "real", "prompt": "CRM for agency with dashboard, pipeline, and role-based access."},
    {"id": "real_08", "kind": "real", "prompt": "Lightweight CRM with contacts, activities, reminders, and reports."},
    {"id": "real_09", "kind": "real", "prompt": "Create a CRM with accounts, deals, notes, and subscription plans."},
    {"id": "real_10", "kind": "real", "prompt": "Build CRM with contacts, tasks, payments, and admin analytics."},
    {"id": "edge_01", "kind": "edge", "prompt": "Build something for sales etc"},
    {"id": "edge_02", "kind": "edge", "prompt": "Need CRM but no modules specified"},
    {"id": "edge_03", "kind": "edge", "prompt": "Everything should be premium and free"},
    {"id": "edge_04", "kind": "edge", "prompt": "No auth but role based access required"},
    {"id": "edge_05", "kind": "edge", "prompt": "API only and no database allowed"},
    {"id": "edge_06", "kind": "edge", "prompt": "Contacts must exist but contacts table should not exist"},
    {"id": "edge_07", "kind": "edge", "prompt": "Do whatever"},
    {"id": "edge_08", "kind": "edge", "prompt": "Incomplete"},
    {"id": "edge_09", "kind": "edge", "prompt": "Need dashboard insights but zero data entities"},
    {"id": "edge_10", "kind": "edge", "prompt": "Build CRM and not CRM at the same time"},
]
