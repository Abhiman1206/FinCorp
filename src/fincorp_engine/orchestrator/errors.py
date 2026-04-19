from __future__ import annotations

from dataclasses import dataclass

from fincorp_engine.orchestrator.error_registry import ErrorCode, get_error_spec


@dataclass(frozen=True)
class OrchestratorError(Exception):
    error_code: str
    message: str
    stage: str
    http_status: int
    retryable: bool = False


def orchestrator_error(
    *,
    error_code: ErrorCode,
    stage: str,
    message: str | None = None,
) -> OrchestratorError:
    spec = get_error_spec(error_code)
    return OrchestratorError(
        error_code=spec.code.value,
        message=message or spec.default_message,
        stage=stage,
        http_status=spec.http_status,
        retryable=spec.retryable,
    )


def timeout_error(*, stage: str) -> OrchestratorError:
    return orchestrator_error(
        error_code=ErrorCode.STAGE_TIMEOUT,
        stage=stage,
        message=f"{stage} stage exceeded timeout budget.",
    )


def dependency_outage_error(*, stage: str) -> OrchestratorError:
    return orchestrator_error(
        error_code=ErrorCode.DEPENDENCY_OUTAGE,
        stage=stage,
    )


def model_inference_error(*, stage: str) -> OrchestratorError:
    return orchestrator_error(
        error_code=ErrorCode.MODEL_INFERENCE_ERROR,
        stage=stage,
    )