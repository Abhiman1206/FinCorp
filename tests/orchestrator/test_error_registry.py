from fincorp_engine.orchestrator.error_registry import ERROR_REGISTRY, ErrorCode, get_error_spec


def test_error_registry_has_unique_enum_backed_codes() -> None:
    codes = [spec.code.value for spec in ERROR_REGISTRY.values()]
    assert len(codes) == len(set(codes))


def test_error_registry_spec_for_dependency_outage_is_retryable() -> None:
    spec = get_error_spec(ErrorCode.DEPENDENCY_OUTAGE)
    assert spec.http_status == 503
    assert spec.retryable is True
