"""Database-backed institutional Facility Registry, Alias Resolver, and Facility Grants (v2).

Replaces hardcoded synthetic facility enums for /v2 institutional workflows while
keeping /v1 synthetic DEMO-A/B/C behavior 100% intact.
"""

from __future__ import annotations

import calendar
import re
from datetime import UTC, date, datetime
from typing import Any
from uuid import uuid4

from .audit import record
from .identity import AccessError, User

_ARABIC_MAP = str.maketrans({
    "أ": "ا",
    "إ": "ا",
    "آ": "ا",
    "ٱ": "ا",
    "ة": "ه",
    "ى": "ي",
    "ـ": "",
})
_WS_RE = re.compile(r"\s+")
_DIACRITICS_RE = re.compile(r"[\u064B-\u065F\u0670]")
_CODE_RE = re.compile(r"^[A-Z0-9][A-Z0-9_-]{1,47}$")
_PERIOD_RE = re.compile(r"^(20\d{2})-(0[1-9]|1[0-2])$")


def normalize_arabic(text: str | None) -> str:
    """Deterministically normalize Arabic/English labels without fuzzy merging."""
    if not text:
        return ""
    cleaned = _DIACRITICS_RE.sub("", str(text).strip())
    cleaned = cleaned.translate(_ARABIC_MAP)
    cleaned = _WS_RE.sub(" ", cleaned)
    return cleaned.strip().lower()


def _now_iso() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


# ---------------------------------------------------------------------------
# Authorization (facility_grants_v2)
# ---------------------------------------------------------------------------


def granted_facility_ids(db: Any, user: User) -> tuple[str, ...]:
    """Return authorized facility IDs for /v2 endpoints. Fail-closed for non-admins."""
    if user.role == "admin":
        rows = db.execute("SELECT id FROM facilities WHERE status != 'retired' ORDER BY facility_code").fetchall()
        return tuple(r[0] for r in rows)
    rows = db.execute(
        "SELECT g.facility_id FROM facility_grants_v2 AS g "
        "JOIN facilities AS f ON f.id = g.facility_id "
        "WHERE g.actor_id = ? AND f.status != 'retired' ORDER BY f.facility_code",
        (user.id,),
    ).fetchall()
    return tuple(r[0] for r in rows)


def require_facility_access(db: Any, user: User, facility_ids: list[str] | tuple[str, ...] | set[str]) -> None:
    """Enforce server-side cross-facility access control on institutional /v2 routes."""
    requested = {fid for fid in facility_ids if fid}
    if not requested:
        return
    if user.role == "admin":
        return
    allowed = set(granted_facility_ids(db, user))
    if not requested <= allowed:
        raise AccessError(403, "facility_scope_denied", "You do not have access to one or more requested facilities.")


def set_facility_grants_v2(
    db: Any,
    *,
    actor_id: str,
    facility_ids: list[str],
    granted_by: str,
    correlation_id: str,
    role_scope: str = "standard",
) -> list[str]:
    """Replace an actor's institutional facility grants atomically (admin-only)."""
    exists_user = db.execute("SELECT 1 FROM users WHERE id = ?", (actor_id,)).fetchone()
    if not exists_user:
        raise AccessError(404, "user_not_found", "The target user account was not found.")

    unique_ids = sorted(set(facility_ids))
    if unique_ids:
        placeholders = ",".join("?" for _ in unique_ids)
        found = {
            r[0]
            for r in db.execute(f"SELECT id FROM facilities WHERE id IN ({placeholders})", unique_ids).fetchall()
        }
        missing = sorted(set(unique_ids) - found)
        if missing:
            raise AccessError(422, "unknown_facility", f"Unknown facility ID(s): {', '.join(missing)}")

    db.execute("DELETE FROM facility_grants_v2 WHERE actor_id = ?", (actor_id,))
    now = _now_iso()
    for fid in unique_ids:
        db.execute(
            "INSERT INTO facility_grants_v2 (actor_id, facility_id, role_scope, granted_by, granted_at) "
            "VALUES (?, ?, ?, ?, ?)",
            (actor_id, fid, role_scope, granted_by, now),
        )
    record(db, granted_by, correlation_id, "facility_grants_v2.updated", actor_id, count=len(unique_ids))
    return unique_ids


# ---------------------------------------------------------------------------
# Facilities, Reporting Groups, Participation & Aliases
# ---------------------------------------------------------------------------


def list_facilities(db: Any, user: User) -> list[dict[str, Any]]:
    allowed = set(granted_facility_ids(db, user))
    if not allowed:
        return []
    placeholders = ",".join("?" for _ in allowed)
    rows = db.execute(
        f"""SELECT id, facility_code, name_ar, name_en, facility_type, parent_facility_id,
                   governorate, region, latitude, longitude, status, effective_from, effective_to,
                   verification_status, created_at
            FROM facilities WHERE id IN ({placeholders}) ORDER BY facility_code""",
        sorted(allowed),
    ).fetchall()
    alias_rows = db.execute(
        f"SELECT facility_id, source_family, raw_alias, normalized_alias FROM facility_aliases "
        f"WHERE active = 1 AND facility_id IN ({placeholders}) ORDER BY raw_alias",
        sorted(allowed),
    ).fetchall()
    aliases_by_fac: dict[str, list[dict[str, str]]] = {}
    for fid, sf, raw, norm in alias_rows:
        aliases_by_fac.setdefault(fid, []).append(
            {"source_family": sf, "raw_alias": raw, "normalized_alias": norm}
        )
    part_rows = db.execute(
        f"SELECT facility_id, domain_code, expected_flag FROM facility_domain_participation "
        f"WHERE facility_id IN ({placeholders}) ORDER BY domain_code",
        sorted(allowed),
    ).fetchall()
    domains_by_fac: dict[str, list[str]] = {}
    for fid, dcode, expected in part_rows:
        if expected:
            domains_by_fac.setdefault(fid, []).append(dcode)

    return [
        {
            "id": r[0],
            "facility_code": r[1],
            "name_ar": r[2],
            "name_en": r[3],
            "facility_type": r[4],
            "parent_facility_id": r[5],
            "governorate": r[6],
            "region": r[7],
            "latitude": r[8],
            "longitude": r[9],
            "status": r[10],
            "effective_from": r[11],
            "effective_to": r[12],
            "verification_status": r[13],
            "created_at": r[14],
            "aliases": aliases_by_fac.get(r[0], []),
            "domains": domains_by_fac.get(r[0], []),
        }
        for r in rows
    ]


def create_facility(
    db: Any,
    *,
    facility_code: str,
    name_ar: str,
    name_en: str,
    facility_type: str = "teaching_hospital",
    parent_facility_id: str | None = None,
    governorate: str | None = None,
    region: str | None = None,
    verification_status: str = "provisional",
    domains: list[str] | None = None,
    actor_id: str,
    correlation_id: str,
) -> dict[str, Any]:
    code = facility_code.strip().upper()
    if not _CODE_RE.fullmatch(code):
        raise AccessError(422, "invalid_facility_code", "Facility code must be 2-48 uppercase ASCII chars (A-Z, 0-9, _, -).")
    if db.execute("SELECT 1 FROM facilities WHERE facility_code = ?", (code,)).fetchone():
        raise AccessError(409, "duplicate_facility_code", f"Facility code '{code}' already exists.")
    if parent_facility_id:
        if not db.execute("SELECT 1 FROM facilities WHERE id = ?", (parent_facility_id,)).fetchone():
            raise AccessError(422, "unknown_parent_facility", "Parent facility does not exist.")

    fid = code if code.startswith(("DEMO-", "SYN-")) else str(uuid4())
    now = _now_iso()
    db.execute(
        """INSERT INTO facilities (
               id, facility_code, name_ar, name_en, facility_type, parent_facility_id,
               governorate, region, status, effective_from, verification_status, created_at
           ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'active', '2026-01-01', ?, ?)""",
        (fid, code, name_ar.strip(), name_en.strip(), facility_type, parent_facility_id,
         governorate, region, verification_status, now),
    )
    # Automatically register canonical Arabic & English names as active aliases if not colliding.
    for raw_label in (name_ar.strip(), name_en.strip(), code):
        norm = normalize_arabic(raw_label)
        if norm and not db.execute(
            "SELECT 1 FROM facility_aliases WHERE source_family = 'any' AND normalized_alias = ? AND active = 1",
            (norm,),
        ).fetchone():
            db.execute(
                """INSERT INTO facility_aliases
                   (id, facility_id, reporting_group_id, source_family, raw_alias, normalized_alias, active, approved_by, created_at)
                   VALUES (?, ?, NULL, 'any', ?, ?, 1, ?, ?)""",
                (str(uuid4()), fid, raw_label, norm, actor_id, now),
            )
    for dcode in (domains or ["critical_care"]):
        db.execute(
            "INSERT INTO facility_domain_participation (facility_id, domain_code, effective_from, expected_flag) "
            "VALUES (?, ?, '2026-01-01', 1)",
            (fid, dcode.strip().lower()),
        )
    record(db, actor_id, correlation_id, "facility.registered", fid, code=code)
    return {
        "id": fid,
        "facility_code": code,
        "name_ar": name_ar.strip(),
        "name_en": name_en.strip(),
        "facility_type": facility_type,
        "parent_facility_id": parent_facility_id,
        "governorate": governorate,
        "region": region,
        "status": "active",
        "verification_status": verification_status,
        "domains": [d.strip().lower() for d in (domains or ["critical_care"])],
        "created_at": now,
    }


def create_reporting_group(
    db: Any,
    *,
    group_code: str,
    name_ar: str,
    name_en: str,
    group_scope: str = "all_domains",
    member_facility_ids: list[str],
    actor_id: str,
    correlation_id: str,
) -> dict[str, Any]:
    code = group_code.strip().upper()
    if not _CODE_RE.fullmatch(code):
        raise AccessError(422, "invalid_group_code", "Reporting group code must be uppercase ASCII.")
    if db.execute("SELECT 1 FROM reporting_groups WHERE group_code = ?", (code,)).fetchone():
        raise AccessError(409, "duplicate_group_code", f"Reporting group '{code}' already exists.")
    unique_members = sorted(set(member_facility_ids))
    if not unique_members:
        raise AccessError(422, "empty_reporting_group", "A reporting group must include at least one facility.")
    placeholders = ",".join("?" for _ in unique_members)
    found = {r[0] for r in db.execute(f"SELECT id FROM facilities WHERE id IN ({placeholders})", unique_members).fetchall()}
    if len(found) != len(unique_members):
        raise AccessError(422, "unknown_facility", "One or more member facilities do not exist.")

    gid = code if code.startswith("SYN-") else str(uuid4())
    now = _now_iso()
    db.execute(
        "INSERT INTO reporting_groups (id, group_code, name_ar, name_en, group_scope, active, created_at) "
        "VALUES (?, ?, ?, ?, ?, 1, ?)",
        (gid, code, name_ar.strip(), name_en.strip(), group_scope, now),
    )
    for fid in unique_members:
        db.execute(
            "INSERT INTO reporting_group_members (group_id, facility_id, effective_from) VALUES (?, ?, '2026-01-01')",
            (gid, fid),
        )
    record(db, actor_id, correlation_id, "reporting_group.created", gid, members=len(unique_members))
    return {
        "id": gid,
        "group_code": code,
        "name_ar": name_ar.strip(),
        "name_en": name_en.strip(),
        "group_scope": group_scope,
        "member_facility_ids": unique_members,
        "created_at": now,
    }


def list_reporting_groups(db: Any, user: User) -> list[dict[str, Any]]:
    allowed = set(granted_facility_ids(db, user))
    rows = db.execute(
        "SELECT id, group_code, name_ar, name_en, group_scope, active, created_at "
        "FROM reporting_groups WHERE active = 1 ORDER BY group_code"
    ).fetchall()
    out = []
    for r in rows:
        members = [
            m[0]
            for m in db.execute(
                "SELECT facility_id FROM reporting_group_members WHERE group_id = ? ORDER BY facility_id",
                (r[0],),
            ).fetchall()
        ]
        if user.role == "admin" or (members and set(members) <= allowed):
            out.append({
                "id": r[0],
                "group_code": r[1],
                "name_ar": r[2],
                "name_en": r[3],
                "group_scope": r[4],
                "member_facility_ids": members,
                "created_at": r[6],
            })
    return out


def register_alias(
    db: Any,
    *,
    raw_alias: str,
    source_family: str = "any",
    facility_id: str | None = None,
    reporting_group_id: str | None = None,
    actor_id: str,
    correlation_id: str,
) -> dict[str, Any]:
    """Register a normalized alias while strictly blocking collisions across facilities."""
    if bool(facility_id) == bool(reporting_group_id):
        raise AccessError(422, "invalid_alias_target", "Specify exactly one of facility_id or reporting_group_id.")
    norm = normalize_arabic(raw_alias)
    if not norm:
        raise AccessError(422, "empty_alias", "Alias text cannot be empty after normalization.")
    sf = source_family.strip().lower() or "any"

    if facility_id and not db.execute("SELECT 1 FROM facilities WHERE id = ?", (facility_id,)).fetchone():
        raise AccessError(404, "facility_not_found", "Target facility not found.")
    if reporting_group_id and not db.execute("SELECT 1 FROM reporting_groups WHERE id = ?", (reporting_group_id,)).fetchone():
        raise AccessError(404, "group_not_found", "Target reporting group not found.")

    # Collision check within same source_family AND against global 'any' if targeting a different entity.
    existing = db.execute(
        "SELECT id, facility_id, reporting_group_id, source_family FROM facility_aliases "
        "WHERE active = 1 AND normalized_alias = ? AND source_family IN (?, 'any')",
        (norm, sf),
    ).fetchall()
    for ex_id, ex_fac, ex_grp, ex_sf in existing:
        same_target = (ex_fac == facility_id) and (ex_grp == reporting_group_id)
        if not same_target and (ex_sf == sf or sf == "any" or ex_sf == "any"):
            raise AccessError(
                409,
                "alias_collision",
                f"Normalized alias '{norm}' is already mapped to another institutional entity.",
            )
        if same_target and ex_sf == sf:
            return {
                "id": ex_id,
                "facility_id": facility_id,
                "reporting_group_id": reporting_group_id,
                "source_family": sf,
                "raw_alias": raw_alias.strip(),
                "normalized_alias": norm,
            }

    aid = str(uuid4())
    now = _now_iso()
    db.execute(
        """INSERT INTO facility_aliases
           (id, facility_id, reporting_group_id, source_family, raw_alias, normalized_alias, active, approved_by, created_at)
           VALUES (?, ?, ?, ?, ?, ?, 1, ?, ?)""",
        (aid, facility_id, reporting_group_id, sf, raw_alias.strip(), norm, actor_id, now),
    )
    record(db, actor_id, correlation_id, "facility_alias.registered", aid, source_family=sf)
    return {
        "id": aid,
        "facility_id": facility_id,
        "reporting_group_id": reporting_group_id,
        "source_family": sf,
        "raw_alias": raw_alias.strip(),
        "normalized_alias": norm,
        "created_at": now,
    }


def resolve_entity_alias(
    db: Any,
    raw_label: str,
    *,
    source_family: str = "any",
) -> tuple[str | None, str | None, str | None]:
    """Deterministically resolve an Arabic/English label to (facility_id, reporting_group_id, error_code).

    Never performs fuzzy matching or automatic merging.
    """
    norm = normalize_arabic(raw_label)
    if not norm:
        return None, None, "unresolved_mapping"

    sf = source_family.strip().lower() or "any"
    # 1. Exact source-scoped alias lookup
    rows = db.execute(
        "SELECT facility_id, reporting_group_id FROM facility_aliases "
        "WHERE active = 1 AND source_family = ? AND normalized_alias = ?",
        (sf, norm),
    ).fetchall()
    if len(rows) == 1:
        return rows[0][0], rows[0][1], None
    if len(rows) > 1:
        return None, None, "ambiguous_alias"

    # 2. Global 'any' fallback
    if sf != "any":
        rows = db.execute(
            "SELECT facility_id, reporting_group_id FROM facility_aliases "
            "WHERE active = 1 AND source_family = 'any' AND normalized_alias = ?",
            (norm,),
        ).fetchall()
        if len(rows) == 1:
            return rows[0][0], rows[0][1], None
        if len(rows) > 1:
            return None, None, "ambiguous_alias"

    # 3. Direct canonical facility_code match
    fac = db.execute(
        "SELECT id FROM facilities WHERE lower(facility_code) = ? AND status != 'retired'",
        (norm,),
    ).fetchone()
    if fac:
        return fac[0], None, None

    return None, None, "unresolved_mapping"


def list_aliases(db: Any, user: User) -> list[dict[str, Any]]:
    allowed = set(granted_facility_ids(db, user))
    rows = db.execute(
        "SELECT id, facility_id, reporting_group_id, source_family, raw_alias, normalized_alias, active, created_at "
        "FROM facility_aliases WHERE active = 1 ORDER BY source_family, raw_alias"
    ).fetchall()
    return [
        {
            "id": r[0],
            "facility_id": r[1],
            "reporting_group_id": r[2],
            "source_family": r[3],
            "raw_alias": r[4],
            "normalized_alias": r[5],
            "created_at": r[7],
        }
        for r in rows
        if user.role == "admin" or (r[1] in allowed)
    ]


# ---------------------------------------------------------------------------
# Reporting Periods & Specialties Reference
# ---------------------------------------------------------------------------


def ensure_reporting_period(db: Any, period_key: str) -> dict[str, Any]:
    """Create or return a calendar-verified monthly reporting period (YYYY-MM)."""
    m = _PERIOD_RE.fullmatch(period_key.strip())
    if not m:
        raise AccessError(422, "invalid_period_key", "Reporting period must use YYYY-MM format (e.g. 2026-10).")
    year, month = int(m.group(1)), int(m.group(2))
    days = calendar.monthrange(year, month)[1]
    start = date(year, month, 1).isoformat()
    end = date(year, month, days).isoformat()
    half = "H1" if month <= 6 else "H2"
    existing = db.execute(
        "SELECT period_key, year, month, period_start, period_end, days_in_month, fiscal_half, status, created_at "
        "FROM reporting_periods WHERE period_key = ?",
        (period_key,),
    ).fetchone()
    if existing:
        return {
            "period_key": existing[0], "year": existing[1], "month": existing[2],
            "period_start": existing[3], "period_end": existing[4], "days_in_month": existing[5],
            "fiscal_half": existing[6], "status": existing[7], "created_at": existing[8],
        }
    now = _now_iso()
    db.execute(
        """INSERT INTO reporting_periods
           (period_key, year, month, period_start, period_end, days_in_month, fiscal_half, status, created_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, 'open', ?)""",
        (period_key, year, month, start, end, days, half, now),
    )
    return {
        "period_key": period_key, "year": year, "month": month,
        "period_start": start, "period_end": end, "days_in_month": days,
        "fiscal_half": half, "status": "open", "created_at": now,
    }


def list_reporting_periods(db: Any) -> list[dict[str, Any]]:
    rows = db.execute(
        "SELECT period_key, year, month, period_start, period_end, days_in_month, fiscal_half, status, created_at "
        "FROM reporting_periods ORDER BY period_key DESC"
    ).fetchall()
    return [
        {
            "period_key": r[0], "year": r[1], "month": r[2],
            "period_start": r[3], "period_end": r[4], "days_in_month": r[5],
            "fiscal_half": r[6], "status": r[7], "created_at": r[8],
        }
        for r in rows
    ]


def specialty_lookup_map(db: Any) -> dict[str, str]:
    """Build normalized Arabic/English -> specialty_code map from medical_specialties."""
    rows = db.execute("SELECT code, name_ar, name_en FROM medical_specialties").fetchall()
    mapping: dict[str, str] = {}
    for code, name_ar, name_en in rows:
        mapping[normalize_arabic(code)] = code
        mapping[normalize_arabic(name_ar)] = code
        mapping[normalize_arabic(name_en)] = code
    return mapping
