# Phase 9 Performance and Reliability Checklist

## Scope

- Phase: Phase 9 Performance and Reliability Hardening.
- Baseline dependencies: Phases 1 to 8 complete and stable.
- Goal: p95 latency <= 3 seconds at >= 50 concurrent requests with active dashboards and alerts.

## SLO Gate Definitions

1. API latency SLO
- p50 <= 1.5s
- p95 <= 3.0s
- p99 <= 5.0s

2. Concurrency SLO
- Sustained >= 50 concurrent requests in steady-state scenario.

3. Reliability SLO
- Error rate under load <= 1% excluding explicit 4xx validation failures.
- Geocoding dependency outage does not crash service and maps to normalized error responses.

4. Cache effectiveness targets
- Geocoding cache hit ratio >= 60% in steady-state mixed traffic after warm-up.

## Telemetry Naming and Label Policy

1. Metric prefix
- fincorp_

2. Label cardinality rules
- Allowed labels: method, route, status_code, stage, outcome, provider.
- Disallowed labels: address, lat, lng, request_id, caller_reference_id, free-form user input.

3. Histogram units
- HTTP and external dependency latency in seconds.
- Orchestrator stage latency in milliseconds.

## Verification Artifacts Required for Phase Completion

1. Test artifacts
- Passing regression test suite.
- Telemetry endpoint and metrics assertions.

2. Load artifacts
- k6 baseline and steady-state result outputs.
- Before and after summary with p50/p95/p99 and error rates.

3. Observability artifacts
- Dashboard references for API SLO, stage timings, cache effectiveness, dependency health.
- Alert rule definitions and evidence that rules are active.

## Exit Criteria

- All SLO gates pass.
- Dashboards and alert rules are present and active.
- No release-blocking reliability regressions are introduced.
