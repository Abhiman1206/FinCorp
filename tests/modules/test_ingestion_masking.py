from fincorp_engine.observability.logging import mask_pii


def test_mask_pii_redacts_address_and_coordinates() -> None:
    payload = {
        "address": "123 Main Street, Pune",
        "coordinates": {"lat": 18.5204, "lng": 73.8567},
        "property_type": "RESIDENTIAL",
    }

    masked = mask_pii(payload)

    assert masked["address"] == "***"
    assert masked["coordinates"]["lat"] == "***"
    assert masked["coordinates"]["lng"] == "***"
    assert masked["property_type"] == "RESIDENTIAL"
