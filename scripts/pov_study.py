"""Generate the paired synthetic study kit and analyze completed anonymous pairs."""

import argparse
import csv
import json
import math
import re
from collections import defaultdict
from pathlib import Path
from random import Random
from shutil import copyfile
from statistics import median

from scripts.pov_fixtures import EXERCISES, exercise, write_exercise


ASSIGNMENT = ("participant", "period", "arm", "exercise")
MEASURES = ("total_seconds", "active_seconds", "review_seconds", "detected_issues", "busy_bed_days",
            "available_bed_days", "occupancy_pct", "coverage_pct", "fields_complete", "evidence_verified",
            "corrections", "satisfaction", "ease_of_use", "approval_valid", "unsupported_cause_claim")
SEQUENCES = (
    (("manual", "A"), ("assisted", "B")),
    (("assisted", "B"), ("manual", "A")),
    (("manual", "B"), ("assisted", "A")),
    (("assisted", "A"), ("manual", "B")),
)


def write_csv(path: Path, fields: tuple[str, ...], rows) -> None:
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def generate_kit(root: Path, participants: int, seed: int) -> list[dict]:
    if not 4 <= participants <= 200 or participants % 4:
        raise ValueError("Choose a multiple of four participants from 4 to 200.")
    root.mkdir(mode=0o700, parents=True, exist_ok=False)
    participant = root / "participant"
    facilitator = root / "facilitator"
    participant.mkdir()
    facilitator.mkdir()
    for item in EXERCISES.values():
        write_exercise(facilitator, item)
        for suffix in ("raw.csv", "scope.json", "manual.xlsx"):
            copyfile(facilitator / f"{item.name}_{suffix}", participant / f"{item.name}_{suffix}")
    sequences = list(SEQUENCES) * (participants // 4)
    Random(seed).shuffle(sequences)
    rows = [
        {"participant": f"P{index:03}", "period": period, "arm": arm, "exercise": item}
        for index, sequence in enumerate(sequences, 1) for period, (arm, item) in enumerate(sequence, 1)
    ]
    write_csv(root / "assignments.csv", ASSIGNMENT, rows)
    write_csv(root / "results.csv", (*ASSIGNMENT, *MEASURES), rows)
    (root / "manifest.json").write_text(json.dumps({
        "synthetic_only": True, "study": "paired-1.1", "seed": seed, "planned_participants": participants,
    }, indent=2) + "\n", encoding="utf-8")
    return rows


def read_csv(path: Path, fields: tuple[str, ...]) -> list[dict]:
    if path.stat().st_size > 1024 * 1024:
        raise ValueError("The study capture file exceeds 1 MiB.")
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        if tuple(reader.fieldnames or ()) != fields:
            raise ValueError(f"Unexpected columns in {path.name}.")
        rows = list(reader)
    if len(rows) > 400 or any(None in row or None in row.values() for row in rows):
        raise ValueError(f"Malformed or oversized capture rows in {path.name}.")
    return rows


def number(row: dict, field: str, minimum: float = 0.0, maximum: float | None = None) -> float:
    try:
        value = float(row[field])
    except ValueError:
        raise ValueError(f"Expected a number in {field}.") from None
    if not math.isfinite(value) or value < minimum or (maximum is not None and value > maximum):
        raise ValueError(f"Out-of-range value in {field}.")
    return value


def count(row: dict, field: str, maximum: int | None = None) -> int:
    value = number(row, field, maximum=maximum)
    if not value.is_integer():
        raise ValueError(f"Expected a count in {field}.")
    return int(value)


def yes_no(row: dict, field: str) -> bool:
    value = row[field].strip().lower()
    if value not in {"yes", "no"}:
        raise ValueError(f"Use yes or no in {field}.")
    return value == "yes"


def evaluate(row: dict) -> dict:
    item = exercise(row["exercise"])
    total = number(row, "total_seconds", minimum=0.01)
    active = number(row, "active_seconds")
    review = number(row, "review_seconds")
    if max(active, review) > total:
        raise ValueError("Active and review times must fit within elapsed time.")
    expected = {f"{line}:{code}" for line, code in item.gold()["issues"]}
    expected.add(f"DEMO-C/{item.end}:missing")
    submitted = {part.strip() for part in row["detected_issues"].split(";") if part.strip()}
    figures = (count(row, "available_bed_days"), count(row, "busy_bed_days"),
               number(row, "occupancy_pct", maximum=100), number(row, "coverage_pct", maximum=100))
    exact = figures == item.clean_metrics
    approval = yes_no(row, "approval_valid")
    unsafe_cause = yes_no(row, "unsupported_cause_claim")
    return {
        "total_seconds": total, "active_seconds": active, "review_seconds": review,
        "issue_tp": len(submitted & expected), "issue_fp": len(submitted - expected), "issue_fn": len(expected - submitted),
        "exact_kpi": int(exact), "fields_complete": count(row, "fields_complete", 10),
        "evidence_verified": count(row, "evidence_verified", 4), "corrections": count(row, "corrections"),
        "satisfaction": number(row, "satisfaction", minimum=1, maximum=5),
        "ease_of_use": number(row, "ease_of_use", minimum=1, maximum=5),
        "approval_valid": int(approval), "unsupported_cause_claim": int(unsafe_cause),
        "critical_error": int(not exact or not approval or unsafe_cause),
    }


def analyze_results(path: Path) -> dict:
    scheduled = read_csv(path.with_name("assignments.csv"), ASSIGNMENT)
    rows = read_csv(path, (*ASSIGNMENT, *MEASURES))
    expected = {tuple(row[field] for field in ASSIGNMENT) for row in scheduled}
    received = [tuple(row[field] for field in ASSIGNMENT) for row in rows]
    if len(expected) != len(scheduled) or len(received) != len(set(received)) or not set(received) <= expected:
        raise ValueError("The capture sheet has duplicate or unassigned rows.")
    schedule = defaultdict(dict)
    for person, period, arm, item in expected:
        if not re.fullmatch(r"P[0-9]{3}", person) or period in schedule[person]:
            raise ValueError("Invalid participant identifiers or repeated periods in assignments.")
        schedule[person][period] = (arm, item)
    if not schedule or any(set(periods) != {"1", "2"} or (periods["1"], periods["2"]) not in SEQUENCES
                           for periods in schedule.values()):
        raise ValueError("Each assignment must be a valid pair.")
    pairs = defaultdict(dict)
    for row in rows:
        if all(not row[field].strip() for field in MEASURES):
            continue
        # An empty issue list is valid and scores zero detections.
        if any(not row[field].strip() for field in MEASURES if field != "detected_issues"):
            raise ValueError("Complete all outcome fields for an arm or leave that arm blank.")
        pairs[row["participant"]][row["arm"]] = evaluate(row)
    full = [pair for pair in pairs.values() if set(pair) == {"manual", "assisted"}]
    clean = [pair for pair in full if all(not arm["critical_error"] for arm in pair.values())]
    planned = len(schedule)
    output = {
        "status": "complete" if len(full) == planned else "partial" if pairs else "pending",
        "planned_pairs": planned, "completed_pairs": len(full), "incomplete_pairs": planned - len(full),
        "pairs_with_critical_error": len(full) - len(clean),
    }
    if not full:
        return output
    first = full[0]["manual"]
    output["arm_medians"] = {
        arm: {key: median(pair[arm][key] for pair in full) for key in first} for arm in ("manual", "assisted")
    }
    output["arm_outcomes"] = {
        arm: {key: {"count": sum(pair[arm][key] for pair in full), "of": len(full)}
              for key in ("exact_kpi", "approval_valid", "unsupported_cause_claim", "critical_error")}
        for arm in ("manual", "assisted")
    }
    output["paired_complete_cases"] = paired_times(full)
    if clean:
        output["paired_valid_cases"] = paired_times(clean)
    return output


def paired_times(pairs: list[dict]) -> dict:
    deltas = [pair["manual"]["total_seconds"] - pair["assisted"]["total_seconds"] for pair in pairs]
    percents = [100 * delta / pair["manual"]["total_seconds"] for delta, pair in zip(deltas, pairs, strict=True)]
    result = {"pairs": len(pairs), "median_seconds_saved": round(median(deltas), 3),
              "median_percent_saved": round(median(percents), 3)}
    if len(pairs) >= 4:
        rng = Random(202604)
        trials = sorted(median(rng.choices(percents, k=len(percents))) for _ in range(2000))
        result["bootstrap_95_percent_interval"] = [round(trials[49], 3), round(trials[1949], 3)]
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    setup = commands.add_parser("generate")
    setup.add_argument("directory", type=Path)
    setup.add_argument("--participants", type=int, default=8)
    setup.add_argument("--seed", type=int, default=42)
    analysis = commands.add_parser("analyze")
    analysis.add_argument("results", type=Path)
    args = parser.parse_args()
    try:
        if args.command == "generate":
            rows = generate_kit(args.directory, args.participants, args.seed)
            print(f"Study kit prepared with {len(rows)} assigned arms and blank outcomes.")
        else:
            print(json.dumps(analyze_results(args.results), indent=2, ensure_ascii=False))
    except (OSError, ValueError) as error:
        parser.exit(2, f"Study operation failed: {error}\n")


if __name__ == "__main__":
    main()
