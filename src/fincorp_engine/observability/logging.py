from copy import deepcopy


def mask_pii(payload: dict) -> dict:
    masked = deepcopy(payload)
    _mask_recursive(masked)
    return masked


def _mask_recursive(value: dict | list | str | int | float | bool | None) -> None:
    if isinstance(value, dict):
        for key, nested_value in value.items():
            if key in {"address", "lat", "lng", "email", "phone", "mobile", "name"}:
                value[key] = "***"
                continue

            if key == "coordinates" and isinstance(nested_value, dict):
                value[key] = {
                    "lat": "***" if "lat" in nested_value else nested_value.get("lat"),
                    "lng": "***" if "lng" in nested_value else nested_value.get("lng"),
                }
                continue

            _mask_recursive(nested_value)
        return

    if isinstance(value, list):
        for item in value:
            _mask_recursive(item)
