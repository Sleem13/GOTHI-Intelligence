"""Versioned KPI definitions and provisional local settings."""

from typing import Annotated, Literal

from pydantic import Field, model_validator

from .contracts import Contract, IssueCode


Percentage = Annotated[float, Field(strict=True, ge=0, le=100, allow_inf_nan=False)]
BlockingCode = IssueCode | Literal["missing_unit_day"]


class Policy(Contract):
    occupancy_threshold: Percentage | None = None
    change_threshold: Annotated[float, Field(strict=True, gt=0, le=100, allow_inf_nan=False)] | None = None
    blocking_codes: Annotated[tuple[BlockingCode, ...], Field(max_length=10)] = (
        "duplicate_unit_day", "occupied_exceeds_capacity",
    )

    @model_validator(mode="after")
    def distinct_codes(self):
        if len(self.blocking_codes) != len(set(self.blocking_codes)):
            raise ValueError("Blocking rules must be distinct.")
        return self


class Definition(Contract):
    id: str
    label_ar: str
    label_en: str
    description: str
    numerator: str
    denominator: str
    aggregation: str
    units: str
    missing: str
    zero_denominator: str
    source_fields: tuple[str, ...]
    validation: str
    alert_threshold: float | None = None
    version: str = "1.0.0"
    provisional: Literal[True] = True


VALID = "One validated, in-scope record per unit-day; counts must satisfy 0 ≤ occupied ≤ beds."
MISSING = "Exclude absent and quarantined rows; retain submitted zero."
OCCUPANCY = Definition(
    id="weighted_occupancy", label_ar="الإشغال المرجّح", label_en="Weighted occupancy",
    description="Occupied bed-days as a share of available bed-days.",
    numerator="Sum of occupied bed-days", denominator="Sum of available bed-days",
    aggregation="Ratio of sums multiplied by 100, rounded to two decimals.", units="percent",
    missing=MISSING, zero_denominator="Undefined (null).", source_fields=("unit", "day", "beds", "occupied"),
    validation=VALID,
)
COMPLETENESS = Definition(
    id="coverage", label_ar="اكتمال البيانات", label_en="Reporting completeness",
    description="Validated unit-days as a share of the explicit scope.",
    numerator="Count of unique validated unit-days", denominator="Expected units × inclusive scope days",
    aggregation="Ratio of counts multiplied by 100, rounded to two decimals.", units="percent",
    missing="Missing and invalid unit-days remain in the denominator only.",
    zero_denominator="Scope validation requires at least one expected unit-day.",
    source_fields=("unit", "day", "scope.expected_units", "scope.start", "scope.end"), validation=VALID,
)


def count_metric(identifier: str, label_ar: str, label_en: str, field: str) -> Definition:
    return Definition(
        id=identifier, label_ar=label_ar, label_en=label_en, description=f"Period sum of validated {field}.",
        numerator=f"Sum of {field}", denominator="Not applicable to a count.",
        aggregation="Sum across unique valid unit-days.", units="bed-days", missing=MISSING,
        zero_denominator="Not a ratio; no valid rows yields null.", source_fields=("unit", "day", field),
        validation=VALID,
    )


CHANGE = Definition(
    id="daily_occupancy_change", label_ar="التغير اليومي في الإشغال", label_en="Daily occupancy change",
    description="Absolute weighted occupancy movement between adjacent, fully reporting days.",
    numerator="Absolute difference between adjacent daily weighted occupancy percentages",
    denominator="Both component occupancy rates require nonzero capacity.",
    aggregation="Subtract the two daily rates at published precision; use the absolute value.",
    units="percentage points", missing="Skip any pair without complete coverage.",
    zero_denominator="Skip any pair with an undefined component rate.",
    source_fields=("unit", "day", "beds", "occupied"), validation=VALID,
)
COUNTS = (
    count_metric("bed_days", "أيام الأسرة المتاحة", "Available bed-days", "beds"),
    count_metric("occupied_bed_days", "أيام الأسرة المشغولة", "Occupied bed-days", "occupied"),
)


def registry(policy: Policy) -> tuple[Definition, ...]:
    return (
        OCCUPANCY.model_copy(update={"alert_threshold": policy.occupancy_threshold}), COMPLETENESS,
        *COUNTS, CHANGE.model_copy(update={"alert_threshold": policy.change_threshold}),
    )
