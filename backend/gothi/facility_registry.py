"""Version-one synthetic registry. Coordinates designate fictional exercise points."""

from datetime import date
from typing import Annotated, Literal

from pydantic import Field

from .contracts import Contract, DEMO_UNITS, Unit


class Facility(Contract):
    id: Unit
    name_ar: str
    name_en: str
    region: str
    governorate: str | None = None
    latitude: Annotated[float, Field(ge=-90, le=90, allow_inf_nan=False)]
    longitude: Annotated[float, Field(ge=-180, le=180, allow_inf_nan=False)]
    version: Literal[1] = 1
    source: Literal["synthetic-registry-v1"] = "synthetic-registry-v1"
    source_date: date = date(2026, 12, 6)
    steward: Literal["synthetic-fixture-maintainers"] = "synthetic-fixture-maintainers"
    verification_status: Literal["synthetic_fixture"] = "synthetic_fixture"
    facility_type: Literal["synthetic_exercise_site"] | None = None


def validate_registry(records: tuple[Facility, ...]) -> tuple[Facility, ...]:
    codes = [facility.id for facility in records]
    if len(codes) != len(set(codes)) or set(codes) != set(DEMO_UNITS):
        raise ValueError("Expected exactly one record for each synthetic facility.")
    return records


REGISTRY = validate_registry((
    Facility(id="DEMO-A", name_ar="مرفق الأفق", name_en="Horizon exercise facility",
             region="الشمال", latitude=30.85, longitude=30.65),
    Facility(id="DEMO-B", name_ar="مرفق الوادي", name_en="Valley exercise facility",
             region="الوسط", latitude=28.12, longitude=30.80),
    Facility(id="DEMO-C", name_ar="مرفق النور", name_en="Light exercise facility",
             region="الجنوب", latitude=25.19, longitude=32.68),
))
