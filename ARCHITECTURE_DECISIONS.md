# Architecture Decisions and Operating Policy

## Goal

Move from script-like generation to an engineered system with controllable behavior, measurable reliability, and execution-aware outputs.

## ADR-01: LLM Control Strategy

- Decision:
  - Use optional LLM orchestration (`USE_LLM=true` + `OPENAI_API_KEY`) with strict JSON-only output.
  - Validate LLM output through Pydantic schema.
  - On any LLM parsing/validation failure, fallback to deterministic orchestration.
- Tradeoff:
  - Pros: resilience and predictability under model errors.
  - Cons: fallback can reduce semantic richness vs model output.

## ADR-02: Validation + Targeted Repair

- Decision:
  - Validate with taxonomy (`missing_key`, `hallucinated_field`, `schema_mismatch`, `logical_inconsistency`).
  - Repair by targeted section regeneration (not blind full retry).
- Tradeoff:
  - Pros: lower repair cost and better debuggability.
  - Cons: if root cause is global, section-only repair can still require multiple retries.

## ADR-03: Execution-Aware Gating

- Decision:
  - Use a runtime adapter + execution simulator.
  - Block outputs on execution failure.
- Tradeoff:
  - Pros: output quality tied to real executability.
  - Cons: strictness can increase rejection rate for ambiguous inputs.

## ADR-04: Reliability Evaluation

- Decision:
  - Add three suites: adversarial, chaos, and load.
  - Add forced-failure repair benchmark with recovery rate.
- Tradeoff:
  - Pros: measurable confidence under stress.
  - Cons: increases evaluation runtime.

## Operating Modes

- Fast:
  - max retries = 1
  - p95 latency target <= 250ms
- Balanced:
  - max retries = 2
  - p95 latency target <= 500ms
- High Assurance:
  - max retries = 3
  - p95 latency target <= 1000ms
  - must pass reliability + repair benchmark before release

## Mode Switching Rules

- If `execution_failed` rate > 5% in benchmark:
  - force High Assurance mode.
- If p95 latency exceeds current target:
  - downshift to faster mode unless reliability is below threshold.
- If `clarification_required` > 20%:
  - enforce stricter intake templates and required fields.
