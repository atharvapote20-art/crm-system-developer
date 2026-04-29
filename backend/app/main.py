from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from .schemas import PromptInput, OutputConfig
from .pipeline import input_processing_layer
from .repair_engine import generate_and_repair
from .execution_engine import run_execution_awareness
from .evaluator import run_evaluation
from .repair_benchmark import run_repair_benchmark
from .reliability_suite import run_reliability_suite
from .quality_gate import run_quality_gate
from .auth_runtime import router as auth_runtime_router


app = FastAPI(title="CRM Generator", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_runtime_router)


@app.exception_handler(RequestValidationError)
async def request_validation_exception_handler(_request: Request, exc: RequestValidationError):
    details = []
    for err in exc.errors():
        err_type = err.get("type", "")
        code = "missing_key"
        if "json" in err_type:
            code = "invalid_json"
        details.append(
            {
                "code": code,
                "stage": "input_processing",
                "message": err.get("msg", "Invalid request"),
                "field_path": ".".join(str(x) for x in err.get("loc", [])),
            }
        )
    return JSONResponse(
        status_code=422,
        content={
            "error": "request_validation_failed",
            "issues": details,
        },
    )


@app.get("/")
def root():
    return {
        "ok": True,
        "service": "crm-generator-fastapi",
        "endpoints": ["/generate", "/health"],
    }


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/evaluate")
def evaluate():
    return run_evaluation(allow_assumptions=True)


@app.get("/evaluate-strict")
def evaluate_strict():
    # Strict mode counts ambiguous prompts as failures requiring clarification.
    return run_evaluation(allow_assumptions=False)


@app.get("/evaluate-repair")
def evaluate_repair():
    return run_repair_benchmark()


@app.get("/reliability")
def reliability():
    return run_reliability_suite(load_iterations=50)


@app.get("/policy")
def policy():
    return {
        "modes": {
            "fast": {"description": "deterministic fallback preferred", "target_p95_latency_ms": 250, "max_retries": 1},
            "balanced": {"description": "llm-if-enabled plus repair", "target_p95_latency_ms": 500, "max_retries": 2},
            "high_assurance": {"description": "strict validation + execution gate + reliability suite", "target_p95_latency_ms": 1000, "max_retries": 3},
        },
        "switch_rules": [
            "If execution_failed rate > 5% in last benchmark, switch to high_assurance.",
            "If p95 latency exceeds mode threshold, downshift to balanced/fast.",
            "If clarification_required spikes above 20%, tighten prompt intake requirements.",
        ],
    }


@app.get("/quality-gate")
def quality_gate():
    return run_quality_gate()


@app.post("/generate", response_model=OutputConfig)
def generate(payload: PromptInput):
    clean_prompt = input_processing_layer(payload.prompt)
    final_config = generate_and_repair(clean_prompt)

    if final_config.intent_ir.ambiguities and not payload.allow_assumptions:
        raise HTTPException(
            status_code=409,
            detail={
                "error": "clarification required",
                "ambiguities": final_config.intent_ir.ambiguities,
                "hint": "Set allow_assumptions=true to proceed with defaults.",
            },
        )

    if not final_config.consistency_report.valid:
        raise HTTPException(
            status_code=422,
            detail={
                "error": "validation_failed_after_repair",
                "consistency_report": final_config.consistency_report.model_dump(),
                "repair_report": final_config.repair_report.model_dump(),
            },
        )

    execution_report = run_execution_awareness(final_config)
    final_config.execution_report = execution_report
    if not execution_report.executable:
        raise HTTPException(
            status_code=422,
            detail={
                "error": "execution_failed",
                "execution_report": execution_report.model_dump(),
                "hint": "Output blocked because generated config is not executable.",
            },
        )

    # Output layer: return strict validated config.
    return final_config
