"""Proposed aggregate domain contracts. No serving endpoint accepts these records."""
from datetime import date
from typing import Annotated, Literal

from pydantic import Field, model_validator

from .contracts import Contract, Unit


Count = Annotated[int, Field(strict=True, ge=0)]
CategoryCode = Annotated[str, Field(pattern=r"^[A-Z][A-Z0-9_-]{0,31}$")]


class PeriodRecord(Contract):
    contract_version: Literal[1]
    facility_id: Unit
    source_ref: Annotated[str, Field(pattern=r"^synthetic-[a-z0-9-]{1,48}$")]
    category_code: CategoryCode
    period_start: date
    period_end: date

    @model_validator(mode="after")
    def check_period(self):
        if self.period_start > self.period_end:
            raise ValueError("The reporting period ends before it starts.")
        return self


class MedicalActivity(PeriodRecord):
    domain: Literal["medical_activity"]
    activity_count: Count


class Workforce(PeriodRecord):
    domain: Literal["workforce"]
    headcount: Count


class WaitingList(PeriodRecord):
    domain: Literal["waiting_list"]
    waiting_time_band: CategoryCode
    aggregate_count: Count


class Training(PeriodRecord):
    domain: Literal["training"]
    program_category: CategoryCode
    completion_count: Count


class Research(PeriodRecord):
    domain: Literal["research"]
    study_count: Count


class Capacity(PeriodRecord):
    domain: Literal["capacity"]
    available_units: Count
    occupied_units: Count

    @model_validator(mode="after")
    def check_capacity(self):
        if self.occupied_units > self.available_units:
            raise ValueError("Occupied units exceed available units.")
        return self


class ServiceCapability(PeriodRecord):
    domain: Literal["service_capability"]
    status: Literal["available", "unavailable", "unknown"]


DomainRecord = Annotated[
    MedicalActivity | Workforce | WaitingList | Training | Research | Capacity | ServiceCapability,
    Field(discriminator="domain"),
]
