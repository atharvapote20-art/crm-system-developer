import json
import os
from typing import Tuple

from .pipeline import llm_orchestration_layer
from .schemas import APISchema, AuthRules, BusinessRules, DBSchema, GenerationMeta, IntentIR, SystemDesign, UISchema


def _llm_enabled() -> bool:
    return os.getenv("USE_LLM", "false").lower() == "true" and bool(os.getenv("OPENAI_API_KEY"))


def _coerce_from_llm_json(payload: dict) -> Tuple[IntentIR, SystemDesign, UISchema, APISchema, DBSchema, AuthRules, BusinessRules]:
    intent = IntentIR.model_validate(payload["intent_ir"])
    design = SystemDesign.model_validate(payload["system_design"])
    ui = UISchema.model_validate(payload["ui_schema"])
    api = APISchema.model_validate(payload["api_schema"])
    db = DBSchema.model_validate(payload["db_schema"])
    auth = AuthRules.model_validate(payload["auth_rules"])
    business = BusinessRules.model_validate(payload["business_rules"])
    return intent, design, ui, api, db, auth, business


def generate_components(clean_prompt: str):
    if not _llm_enabled():
        intent, design, ui, api, db, auth, business = llm_orchestration_layer(clean_prompt)
        meta = GenerationMeta(mode="deterministic", source="rule_engine")
        return intent, design, ui, api, db, auth, business, meta

    model = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
    try:
        from openai import OpenAI  # Local import to keep fallback path resilient.

        client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
        schema_prompt = """
Return ONLY valid JSON with keys:
intent_ir, system_design, ui_schema, api_schema, db_schema, auth_rules, business_rules.
Use predictable deterministic structure and no markdown.
"""
        completion = client.chat.completions.create(
            model=model,
            temperature=0,
            response_format={"type": "json_object"},
            messages=[
                {"role": "system", "content": "You are a strict configuration generator."},
                {"role": "system", "content": schema_prompt},
                {"role": "user", "content": clean_prompt},
            ],
        )
        content = completion.choices[0].message.content or "{}"
        parsed = json.loads(content)
        intent, design, ui, api, db, auth, business = _coerce_from_llm_json(parsed)
        meta = GenerationMeta(mode="llm", source="openai", llm_model=model)
        return intent, design, ui, api, db, auth, business, meta
    except Exception as exc:
        intent, design, ui, api, db, auth, business = llm_orchestration_layer(clean_prompt)
        meta = GenerationMeta(
            mode="fallback",
            source="rule_engine",
            llm_model=model,
            fallback_reason=str(exc),
        )
        return intent, design, ui, api, db, auth, business, meta
