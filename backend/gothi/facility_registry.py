"""Version-one synthetic registry. Coordinates designate fictional exercise points."""

from .contracts import Contract, Unit


class Facility(Contract):
    id: Unit
    name_ar: str
    name_en: str
    region: str
    governorate: str | None = None
    latitude: float
    longitude: float
    version: int = 1
    source: str = "synthetic-registry-v1"
    verification_status: str = "synthetic_fixture"
    facility_type: str | None = None


REGISTRY = (
    Facility(id="DEMO-A", name_ar="مرفق الأفق", name_en="Horizon exercise facility",
             region="الشمال", latitude=30.85, longitude=30.65),
    Facility(id="DEMO-B", name_ar="مرفق الوادي", name_en="Valley exercise facility",
             region="الوسط", latitude=28.12, longitude=30.80),
    Facility(id="DEMO-C", name_ar="مرفق النور", name_en="Light exercise facility",
             region="الجنوب", latitude=25.19, longitude=32.68),
)
