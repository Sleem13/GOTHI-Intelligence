from datetime import date

import pytest
from pydantic import TypeAdapter, ValidationError

from backend.gothi.domain_contracts import DomainRecord
from backend.gothi.facility_registry import Facility, REGISTRY, validate_registry


def test_registry_provenance_and_coordinates():
    assert validate_registry(REGISTRY) == REGISTRY
    raw = REGISTRY[0].model_dump()
    for field, bad in (("latitude", 91), ("longitude", -181), ("steward", ""),
                       ("source_date", "unknown"), ("facility_type", "unverified-category")):
        with pytest.raises(ValidationError):
            Facility.model_validate({**raw, field: bad})
    with pytest.raises(ValueError):
        validate_registry((REGISTRY[0], REGISTRY[0], REGISTRY[2]))


def test_candidate_contracts_are_closed_and_versioned():
    adapter = TypeAdapter(DomainRecord)
    schema = adapter.json_schema()
    assert set(schema["discriminator"]["mapping"]) == {
        "medical_activity", "workforce", "waiting_list", "training", "research",
        "capacity", "service_capability",
    }
    fixture = dict(domain="research", facility_id="DEMO-C", period_start=date(2026, 1, 1),
                   period_end=date(2026, 1, 5), category_code="EXERCISE", study_count=0,
                   contract_version=1, source_ref="synthetic-contract-test")
    assert adapter.validate_python(fixture).study_count == 0
    for changes in ({"patient_id": "excluded"}, {"study_count": -1}, {"facility_id": "external"},
                    {"period_end": date(2025, 1, 1)}, {"contract_version": 2}):
        with pytest.raises(ValidationError):
            adapter.validate_python({**fixture, **changes})
