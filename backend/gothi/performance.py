"""Deterministic executive performance analytics, facility matrix, and evidence-linked findings."""

from collections import defaultdict
from collections.abc import Sequence
from datetime import date
from math import sqrt
from typing import Any

from .contracts import QualityIssue, RowEvidence, UnitDayGap
from .kpis import Policy

WEEKDAYS = (
    (6, "الأحد", "Sun"),
    (0, "الاثنين", "Mon"),
    (1, "الثلاثاء", "Tue"),
    (2, "الأربعاء", "Wed"),
    (3, "الخميس", "Thu"),
    (4, "الجمعة", "Fri"),
    (5, "السبت", "Sat"),
)


def _rate(occupied: int, beds: int) -> float | None:
    if beds <= 0:
        return None
    return round(occupied / beds * 100, 2)


def _stddev(values: Sequence[float]) -> float | None:
    if len(values) < 2:
        return None
    mean = sum(values) / len(values)
    variance = sum((v - mean) ** 2 for v in values) / len(values)
    return round(sqrt(variance), 2)


def build_performance(
    *,
    units: Sequence[str],
    days: Sequence[date],
    visible: Sequence[RowEvidence] | None,
    profile: Sequence[dict[str, Any]],
    gaps: Sequence[UnitDayGap],
    issues: Sequence[QualityIssue],
    issues_available: bool,
    previous: dict[str, Any] | None,
    policy: Policy,
) -> dict[str, Any]:
    """Build deterministic facility scorecards, facility x day matrix, weekday profile, and findings."""
    ordered_units = sorted(units)
    threshold = policy.occupancy_threshold
    gap_map = {(g.unit, g.day): g.status for g in gaps}
    gap_counts: dict[str, int] = defaultdict(int)
    for g in gaps:
        gap_counts[g.unit] += 1

    by_unit: dict[str, list[RowEvidence]] = defaultdict(list)
    by_unit_day: dict[tuple[str, date], RowEvidence] = {}
    if visible is not None:
        for row in visible:
            by_unit[row.unit].append(row)
            by_unit_day[(row.unit, row.day)] = row

    # Determine deterministic ranks only among facilities with 100% completeness and defined occupancy
    complete_rates: list[tuple[float, str]] = []
    for item in profile:
        metrics = item["metrics"]
        if (
            metrics is not None
            and metrics.completeness_pct == 100
            and metrics.period.occupancy_pct is not None
        ):
            complete_rates.append((-metrics.period.occupancy_pct, item["id"]))
    complete_rates.sort()
    ranks: dict[str, int] = {}
    last_rate: float | None = None
    last_rank = 0
    for idx, (neg_rate, uid) in enumerate(complete_rates, 1):
        if last_rate is None or neg_rate != last_rate:
            last_rank = idx
            last_rate = neg_rate
        ranks[uid] = last_rank

    scorecards: list[dict[str, Any]] = []
    for item in profile:
        uid = item["id"]
        metrics = item["metrics"]
        period = metrics.period if metrics else None
        bed_days = period.bed_days if period else None
        occ_days = period.occupied_bed_days if period else None
        free_days = (bed_days - occ_days) if (bed_days is not None and occ_days is not None) else None
        occ_pct = period.occupancy_pct if period else None
        comp_pct = metrics.completeness_pct if metrics else None

        peak_day: str | None = None
        peak_pct: float | None = None
        trough_day: str | None = None
        trough_pct: float | None = None
        volatility: float | None = None
        breach_days: int | None = 0 if (threshold is not None and visible is not None) else None

        if visible is not None:
            unit_rows = sorted(by_unit.get(uid, ()), key=lambda r: r.day)
            daily_pairs: list[tuple[date, float]] = []
            for r in unit_rows:
                r_pct = _rate(r.occupied, r.beds)
                if r_pct is not None:
                    daily_pairs.append((r.day, r_pct))
                    if threshold is not None and r_pct >= threshold:
                        assert breach_days is not None
                        breach_days += 1
            if daily_pairs:
                peak = max(daily_pairs, key=lambda pair: (pair[1], pair[0]))
                trough = min(daily_pairs, key=lambda pair: (pair[1], pair[0]))
                peak_day, peak_pct = peak[0].isoformat(), peak[1]
                trough_day, trough_pct = trough[0].isoformat(), trough[1]
                volatility = _stddev([pair[1] for pair in daily_pairs])

        scorecards.append({
            "id": uid,
            "rank": ranks.get(uid),
            "occupancy_pct": occ_pct,
            "completeness_pct": comp_pct,
            "bed_days": bed_days,
            "occupied_bed_days": occ_days,
            "free_bed_days": free_days,
            "peak_day": peak_day,
            "peak_occupancy_pct": peak_pct,
            "trough_day": trough_day,
            "trough_occupancy_pct": trough_pct,
            "volatility_pp": volatility,
            "threshold_breach_days": breach_days,
            "gap_days": gap_counts.get(uid, 0),
            "source_lines": item["source_lines"],
        })

    # Facility x Day matrix (only when observation rows exist)
    day_strings = [d.isoformat() for d in days]
    matrix_rows: list[dict[str, Any]] = []
    if visible is not None:
        for uid in ordered_units:
            cells: list[dict[str, Any]] = []
            for d in days:
                row = by_unit_day.get((uid, d))
                if row is not None:
                    r_pct = _rate(row.occupied, row.beds)
                    status = "zero_capacity" if r_pct is None else "valid"
                    cells.append({
                        "day": d.isoformat(),
                        "occupancy_pct": r_pct,
                        "occupied": row.occupied,
                        "beds": row.beds,
                        "status": status,
                        "line": row.line,
                    })
                else:
                    g_status = gap_map.get((uid, d), "missing")
                    cells.append({
                        "day": d.isoformat(),
                        "occupancy_pct": None,
                        "occupied": None,
                        "beds": None,
                        "status": g_status,
                        "line": None,
                    })
            matrix_rows.append({"id": uid, "cells": cells})

    # Day-of-week utilization profile
    weekday_profile: list[dict[str, Any]] = []
    if visible is not None:
        wd_beds: dict[int, int] = defaultdict(int)
        wd_occ: dict[int, int] = defaultdict(int)
        wd_valid: dict[int, int] = defaultdict(int)
        for row in visible:
            wd = row.day.weekday()
            wd_beds[wd] += row.beds
            wd_occ[wd] += row.occupied
            wd_valid[wd] += 1
        for wd_num, label_ar, label_en in WEEKDAYS:
            valid_count = wd_valid.get(wd_num, 0)
            beds_sum = wd_beds.get(wd_num, 0) if valid_count else None
            occ_sum = wd_occ.get(wd_num, 0) if valid_count else None
            weekday_profile.append({
                "weekday": wd_num,
                "label_ar": label_ar,
                "label_en": label_en,
                "valid_unit_days": valid_count,
                "bed_days": beds_sum,
                "occupied_bed_days": occ_sum,
                "occupancy_pct": _rate(occ_sum, beds_sum) if (occ_sum is not None and beds_sum is not None) else None,
            })

    # Evidence-linked executive decision-support findings
    findings: list[dict[str, Any]] = []
    if threshold is None:
        findings.append({
            "id": "policy-threshold-unconfigured",
            "severity": "info",
            "code": "threshold_unconfigured",
            "title_ar": "لم يُضبط حد الإشغال في السياسة المحلية",
            "title_en": "No occupancy threshold is configured in local policy",
            "detail_ar": "يمكن للمسؤول تحديد حد إشغال تجريبي من صفحة الإدارة والحوكمة لتفعيل تنبيهات التجاوز دون افتراض قيم غير معتمدة.",
            "detail_en": "An administrator can configure a provisional occupancy threshold in Governance to activate breach tracking without fabricating institutional limits.",
            "metric_value": None,
            "threshold": None,
            "facility_id": None,
            "source_lines": [],
        })
    else:
        for card in scorecards:
            if card["occupancy_pct"] is not None and card["occupancy_pct"] >= threshold:
                findings.append({
                    "id": f"threshold-{card['id']}",
                    "severity": "warning",
                    "code": "occupancy_threshold_exceeded",
                    "title_ar": f"تجاوز حد الإشغال في {card['id']}",
                    "title_en": f"Occupancy threshold exceeded at {card['id']}",
                    "detail_ar": f"بلغ الإشغال المرجّح {card['occupancy_pct']}% مقابل الحد المضبوط {threshold}%.",
                    "detail_en": f"Weighted occupancy reached {card['occupancy_pct']}% against the configured {threshold}% policy threshold.",
                    "metric_value": card["occupancy_pct"],
                    "threshold": threshold,
                    "facility_id": card["id"],
                    "source_lines": card["source_lines"],
                })

    ranked_cards = [c for c in scorecards if c["rank"] is not None and c["occupancy_pct"] is not None]
    if len(ranked_cards) >= 2:
        highest = max(ranked_cards, key=lambda c: c["occupancy_pct"])
        lowest = min(ranked_cards, key=lambda c: c["occupancy_pct"])
        spread = round(highest["occupancy_pct"] - lowest["occupancy_pct"], 2)
        if spread > 0:
            findings.append({
                "id": "facility-spread",
                "severity": "info",
                "code": "facility_spread",
                "title_ar": f"فجوة إشغال بمقدار {spread} نقطة مئوية بين المنشآت المكتملة",
                "title_en": f"{spread} pp occupancy spread across complete facilities",
                "detail_ar": f"الأعلى {highest['id']} ({highest['occupancy_pct']}%) والأدنى {lowest['id']} ({lowest['occupancy_pct']}%).",
                "detail_en": f"Highest is {highest['id']} ({highest['occupancy_pct']}%) vs lowest {lowest['id']} ({lowest['occupancy_pct']}%).",
                "metric_value": spread,
                "threshold": None,
                "facility_id": highest["id"],
                "source_lines": sorted(set(highest["source_lines"]) | set(lowest["source_lines"])),
            })

    if previous is not None:
        pts = previous["points"]
        direction_ar = "ارتفع" if pts > 0 else ("انخفض" if pts < 0 else "استقر")
        direction_en = "increased" if pts > 0 else ("decreased" if pts < 0 else "remained unchanged")
        findings.append({
            "id": "period-shift",
            "severity": "warning" if abs(pts) >= 10 else "info",
            "code": "period_shift",
            "title_ar": f"{direction_ar} الإشغال بمقدار {pts:+.2f} نقطة مئوية مقارنة بالفترة السابقة",
            "title_en": f"Occupancy {direction_en} by {pts:+.2f} pp vs prior equal period",
            "detail_ar": f"فترة المقارنة المكتملة: {previous['start']} إلى {previous['end']}.",
            "detail_en": f"Prior complete comparison period: {previous['start']} to {previous['end']}.",
            "metric_value": pts,
            "threshold": None,
            "facility_id": None,
            "source_lines": list(previous["source_lines"]),
        })

    if gaps or (issues_available and issues):
        affected_lines = sorted({i.line for i in issues}) if issues_available else []
        findings.append({
            "id": "coverage-quality-gaps",
            "severity": "warning",
            "code": "coverage_gaps",
            "title_ar": f"توجد {len(gaps)} فجوة تغطية" + (f" و{len(issues)} ملاحظة تحقق" if issues_available and issues else ""),
            "title_en": f"{len(gaps)} coverage gap(s)" + (f" and {len(issues)} validation issue(s)" if issues_available and issues else ""),
            "detail_ar": "لم يتم تحويل الأيام المفقودة أو غير الصالحة إلى صفر؛ راجع سجل الجودة قبل اعتماد قرار إداري.",
            "detail_en": "Missing or invalid unit-days are never imputed as zero; review quality evidence before administrative decisions.",
            "metric_value": float(len(gaps)),
            "threshold": None,
            "facility_id": None,
            "source_lines": affected_lines,
        })

    return {
        "occupancy_threshold": threshold,
        "change_threshold": policy.change_threshold,
        "scorecards": scorecards,
        "matrix": {"days": day_strings, "rows": matrix_rows},
        "weekday_profile": weekday_profile,
        "findings": findings,
    }
