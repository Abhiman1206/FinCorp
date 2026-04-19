from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class ErrorCode(StrEnum):
    MISSING_MANDATORY_FIELD = "MISSING_MANDATORY_FIELD"
    INVALID_FIELD_VALUE = "INVALID_FIELD_VALUE"
    UNSUPPORTED_PROPERTY_TYPE = "UNSUPPORTED_PROPERTY_TYPE"
    GEOCODING_FAILED = "GEOCODING_FAILED"
    LOCATION_OUTSIDE_COVERAGE = "LOCATION_OUTSIDE_COVERAGE"
    ANALYSIS_FAILED = "ANALYSIS_FAILED"
    MODEL_INFERENCE_ERROR = "MODEL_INFERENCE_ERROR"
    STAGE_TIMEOUT = "STAGE_TIMEOUT"
    DEPENDENCY_OUTAGE = "DEPENDENCY_OUTAGE"


@dataclass(frozen=True)
class ErrorSpec:
    code: ErrorCode
    http_status: int
    default_message: str
    retryable: bool = False


ERROR_REGISTRY: dict[ErrorCode, ErrorSpec] = {
    ErrorCode.MISSING_MANDATORY_FIELD: ErrorSpec(
        code=ErrorCode.MISSING_MANDATORY_FIELD,
        http_status=400,
        default_message="Provide either address or coordinates.",
        retryable=False,
    ),
    ErrorCode.INVALID_FIELD_VALUE: ErrorSpec(
        code=ErrorCode.INVALID_FIELD_VALUE,
        http_status=400,
        default_message="Payload validation failed.",
        retryable=False,
    ),
    ErrorCode.UNSUPPORTED_PROPERTY_TYPE: ErrorSpec(
        code=ErrorCode.UNSUPPORTED_PROPERTY_TYPE,
        http_status=422,
        default_message="Only residential properties are supported in MVP.",
        retryable=False,
    ),
    ErrorCode.GEOCODING_FAILED: ErrorSpec(
        code=ErrorCode.GEOCODING_FAILED,
        http_status=400,
        default_message="Unable to resolve address.",
        retryable=False,
    ),
    ErrorCode.LOCATION_OUTSIDE_COVERAGE: ErrorSpec(
        code=ErrorCode.LOCATION_OUTSIDE_COVERAGE,
        http_status=422,
        default_message="Resolved location is outside MVP supported geographies.",
        retryable=False,
    ),
    ErrorCode.ANALYSIS_FAILED: ErrorSpec(
        code=ErrorCode.ANALYSIS_FAILED,
        http_status=500,
        default_message="Feature engineering stage failed.",
        retryable=True,
    ),
    ErrorCode.MODEL_INFERENCE_ERROR: ErrorSpec(
        code=ErrorCode.MODEL_INFERENCE_ERROR,
        http_status=500,
        default_message="Prediction stage failed to compute valuation outputs.",
        retryable=False,
    ),
    ErrorCode.STAGE_TIMEOUT: ErrorSpec(
        code=ErrorCode.STAGE_TIMEOUT,
        http_status=504,
        default_message="Stage exceeded timeout budget.",
        retryable=True,
    ),
    ErrorCode.DEPENDENCY_OUTAGE: ErrorSpec(
        code=ErrorCode.DEPENDENCY_OUTAGE,
        http_status=503,
        default_message="A required dependency is temporarily unavailable.",
        retryable=True,
    ),
}


def get_error_spec(error_code: ErrorCode) -> ErrorSpec:
    return ERROR_REGISTRY[error_code]