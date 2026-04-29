# QA Checklist Report

This report documents the latest end-to-end QA sweep for the CRM generation system.

## Scope

We tested:
- Completely new prompts
- Mid-way requirement changes
- Ambiguous/conflicting prompts
- One high-pressure long prompt

Validation criteria:
- Output is usable
- Output is consistent
- System does not break under pressure

## Latest Results

Run timestamp: 2026-04-28 (local)

Summary:
- Total cases: 10
- Success: 7
- Clarification required (expected): 3
- Execution failures: 0

### Case Matrix

| Case | Type | Result | Notes |
|---|---|---|---|
| `new_1` | New prompt | Pass | Valid config, execution ok |
| `new_2` | New prompt | Pass | Previously failing, now fixed |
| `new_3` | New prompt | Pass | Valid config, execution ok |
| `midway_base` | Mid-way flow | Pass | Baseline valid |
| `midway_change_1` | Mid-way modified | Pass | Added premium/payments path valid |
| `midway_change_2` | Mid-way modified | Pass | `remove payments` now respected |
| `ambiguous_1` | Ambiguous | Clarification | Expected guard behavior |
| `ambiguous_2` | Ambiguous | Clarification | Expected guard behavior |
| `conflicting_1` | Conflicting | Clarification | Expected guard behavior |
| `pressure_long` | Pressure | Pass | Large prompt remained stable |

## Verdict

- Usable output: **Pass** (for concrete prompts)
- Consistency: **Pass**
- Pressure stability: **Pass**
- Ambiguity handling: **Pass** (clarification gate active)

## Re-run Instructions

Backend must be running:

```powershell
cd "d:\Project\crm system\backend"
uvicorn app.main:app --reload --port 8000
```

Then run QA sweep script (PowerShell) from project root:

```powershell
# Uses 10-case matrix (new, mid-way, ambiguous, pressure)
$tests = @(
  @{name='new_1'; body='{"prompt":"Build a CRM for real estate brokers with leads, property visits, deal stages, and manager approvals."}'},
  @{name='new_2'; body='{"prompt":"Create a healthcare CRM with patient contacts, appointment tasks, support desk role, and analytics dashboard."}'},
  @{name='new_3'; body='{"prompt":"Design an education CRM with student leads, counselor notes, fee payments, and admin reporting."}'},
  @{name='midway_base'; body='{"prompt":"Build CRM with contacts, deals, tasks, manager role."}'},
  @{name='midway_change_1'; body='{"prompt":"Build CRM with contacts, deals, tasks, manager role, and now add subscriptions + payments + premium analytics."}'},
  @{name='midway_change_2'; body='{"prompt":"Same as above but remove payments and add support role with restricted access."}'},
  @{name='ambiguous_1'; body='{"prompt":"Build something for sales etc"}'},
  @{name='ambiguous_2'; body='{"prompt":"Do whatever, but enterprise-grade, maybe CRM maybe not"}'},
  @{name='conflicting_1'; body='{"prompt":"No auth but strict role-based access for admin manager support"}'},
  @{name='pressure_long'; body='{"prompt":"Build a CRM with login, contacts, accounts, deals, tasks, activities, notes, dashboard, analytics, subscriptions, payments, automation, admin, manager, sales rep, support, premium plan, role-based access, and enforce consistency across UI API DB auth business logic."}'}
)

$results = @()
foreach ($t in $tests) {
  $start = Get-Date
  try {
    $res = Invoke-RestMethod -Method Post -Uri "http://localhost:8000/generate" -ContentType "application/json" -Body $t.body
    $lat = ((Get-Date) - $start).TotalMilliseconds
    $results += [pscustomobject]@{
      test = $t.name
      status = 'success'
      latency_ms = [math]::Round($lat,2)
      consistency_valid = $res.consistency_report.valid
      execution_ok = $res.execution_report.executable
      retries = $res.repair_report.retries
      failed_checks = ($res.execution_report.failed_checks | Measure-Object).Count
    }
  } catch {
    $lat = ((Get-Date) - $start).TotalMilliseconds
    $raw = if ($_.ErrorDetails.Message) { $_.ErrorDetails.Message } else { $_.Exception.Message }
    $results += [pscustomobject]@{
      test = $t.name
      status = 'error'
      latency_ms = [math]::Round($lat,2)
      error = $raw
    }
  }
}
$results | ConvertTo-Json -Depth 6
```

## Release Gate (recommended)

Ship only when:
- No `execution_failed` errors on required prompt suite
- Ambiguous/conflicting prompts return clarification (not silent acceptance)
- `consistency_report.valid = true` on all successful outputs
- `execution_report.executable = true` on all successful outputs
