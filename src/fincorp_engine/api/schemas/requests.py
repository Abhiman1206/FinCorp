from enum import StrEnum

from pydantic import AnyHttpUrl, BaseModel, Field


class PropertyType(StrEnum):
    RESIDENTIAL = "RESIDENTIAL"
    COMMERCIAL = "COMMERCIAL"
    INDUSTRIAL = "INDUSTRIAL"


class PropertySubtype(StrEnum):
    APARTMENT = "APARTMENT"
    VILLA = "VILLA"
    INDEPENDENT_HOUSE = "INDEPENDENT_HOUSE"
    PLOT = "PLOT"
    SHOP = "SHOP"
    WAREHOUSE = "WAREHOUSE"


class OccupancyStatus(StrEnum):
    SELF_OCCUPIED = "SELF_OCCUPIED"
    RENTED = "RENTED"
    VACANT = "VACANT"


class LegalStatusIndicator(StrEnum):
    CLEAR = "CLEAR"
    SUSPECTED_ENCUMBRANCE = "SUSPECTED_ENCUMBRANCE"
    DISPUTED = "DISPUTED"


class TenureType(StrEnum):
    FREEHOLD = "FREEHOLD"
    LEASEHOLD = "LEASEHOLD"


class StressScenario(StrEnum):
    BASELINE = "BASELINE"
    RATE_HIKE = "RATE_HIKE"
    PRICE_CORRECTION = "PRICE_CORRECTION"
    LIQUIDITY_FREEZE = "LIQUIDITY_FREEZE"


class ImageSourceTrust(StrEnum):
    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"


class Coordinates(BaseModel):
    lat: float = Field(ge=-90.0, le=90.0)
    lng: float = Field(ge=-180.0, le=180.0)


class PropertyImage(BaseModel):
    url: AnyHttpUrl
    source_trust: ImageSourceTrust = ImageSourceTrust.MEDIUM


class ValuateRequest(BaseModel):
    address: str | None = Field(default=None, min_length=3, max_length=500)
    coordinates: Coordinates | None = None
    property_type: PropertyType
    property_subtype: PropertySubtype
    carpet_area_sqft: float = Field(gt=0)
    age_years: int = Field(ge=0)
    floor_number: int | None = Field(default=None, ge=0)
    total_floors: int | None = Field(default=None, ge=0)
    has_lift: bool | None = None
    occupancy_status: OccupancyStatus | None = None
    monthly_rent_inr: float | None = Field(default=None, ge=0)
    tenure_type: TenureType | None = None
    lease_years_remaining: int | None = Field(default=None, ge=0)
    legal_status_indicator: LegalStatusIndicator | None = None
    legal_context_text: str | None = Field(default=None, max_length=4000)
    rera_registered: bool | None = None
    built_up_area_sqft: float | None = Field(default=None, gt=0)
    images: list[PropertyImage] | None = Field(default=None, max_length=10)
    caller_reference_id: str | None = Field(default=None, max_length=128)


class BatchValuateRequest(BaseModel):
    items: list[ValuateRequest] = Field(min_length=1, max_length=500)
    stress_scenario: StressScenario | None = StressScenario.BASELINE
