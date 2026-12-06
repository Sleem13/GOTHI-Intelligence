"""Frozen synthetic exercises shared by the executive demo and study kit."""

import csv
import json
from dataclasses import dataclass
from datetime import date, timedelta
from io import StringIO
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter


COLUMNS = ("unit", "day", "beds", "occupied")
UNITS = ("DEMO-A", "DEMO-B", "DEMO-C")


@dataclass(frozen=True)
class Exercise:
    name: str
    start: date
    beds: tuple[int, int, int]
    occupancy: tuple[tuple[int, ...], ...]
    clean_metrics: tuple[int, int, float, float]
    dirty_metrics: tuple[int, int, float, float]

    @property
    def end(self) -> date:
        return self.start + timedelta(days=3)

    @property
    def metadata(self) -> dict:
        return {
            "synthetic_only": True,
            "scope": {"start": self.start.isoformat(), "end": self.end.isoformat(), "expected_units": UNITS},
            "mapping": dict(zip(COLUMNS, COLUMNS, strict=True)),
        }

    def records(self, *, corrected: bool = False) -> tuple[tuple, ...]:
        rows = []
        for offset in range(4):
            day = (self.start + timedelta(days=offset)).isoformat()
            for index, unit in enumerate(UNITS):
                if not corrected and (offset, index) == (3, 2):
                    continue
                available = self.beds[index]
                occupied = self.occupancy[index][offset]
                if not corrected and (offset, index) == (2, 1):
                    occupied = available + 2
                rows.append((unit, day, available, occupied))
        if not corrected:
            rows.append(rows[3])
        return tuple(rows)

    def csv_bytes(self, *, corrected: bool = False) -> bytes:
        return self.encode_rows(self.records(corrected=corrected))

    def correction_bytes(self) -> bytes:
        """Supply the synthetic source correction and omitted observation only."""
        clean = self.records(corrected=True)
        return self.encode_rows((clean[7], clean[11]))

    @staticmethod
    def encode_rows(rows: tuple[tuple, ...]) -> bytes:
        buffer = StringIO(newline="")
        writer = csv.writer(buffer, lineterminator="\n")
        writer.writerow(COLUMNS)
        writer.writerows(rows)
        return buffer.getvalue().encode("utf-8")

    def gold(self) -> dict:
        keys = ("bed_days", "occupied_bed_days", "occupancy_pct", "coverage_pct")
        return {
            "fixture": self.name, "synthetic_only": True,
            "clean": dict(zip(keys, self.clean_metrics, strict=True)),
            "dirty": dict(zip(keys, self.dirty_metrics, strict=True)),
            "expected_unit_days": 12, "dirty_valid_unit_days": 9,
            "issues": [[5, "duplicate_unit_day"], [9, "occupied_exceeds_capacity"], [13, "duplicate_unit_day"]],
            "missing": [["DEMO-C", self.end.isoformat()]],
            "valid_source_lines": [2, 3, 4, 6, 7, 8, 10, 11, 12],
            "dirty_remediation": [
                f"Retain one DEMO-A record on {self.start + timedelta(days=1)}.",
                f"Correct DEMO-B occupied beds to {self.occupancy[1][2]} on {self.start + timedelta(days=2)}.",
                f"Add DEMO-C on {self.end} with {self.beds[2]} beds and {self.occupancy[2][3]} occupied.",
            ],
        }


EXERCISES = {
    "A": Exercise("A", date(2026, 4, 1), (60, 40, 20), ((31, 42, 45, 50), (20, 30, 35, 40), (5, 10, 15, 20)),
                  (480, 343, 71.46, 100.0), (360, 246, 68.33, 75.0)),
    "B": Exercise("B", date(2026, 5, 1), (70, 50, 30), ((33, 40, 48, 54), (25, 34, 38, 42), (11, 14, 18, 22)),
                  (600, 379, 63.17, 100.0), (450, 279, 62.0, 75.0)),
}


def exercise(name: str) -> Exercise:
    return EXERCISES[name]


def manual_workbook(item: Exercise, path: Path) -> None:
    """Provide editable raw data and an empty manual worksheet in a local-only XLSX."""
    workbook = Workbook()
    raw = workbook.active
    raw.title = "بيانات اصطناعية"
    raw.append(COLUMNS)
    for row in item.records():
        raw.append(row)
    raw.auto_filter.ref = raw.dimensions
    raw.freeze_panes = "C2"
    score = workbook.create_sheet("ورقة العمل")
    score.append(("البيان", "النتيجة"))
    for label in ("فترة التقرير", "أيام الأسرة", "أيام الأسرة المشغولة", "الإشغال المرجح", "اكتمال البيانات",
                  "مقارنة الوحدات", "مشاكل الجودة", "سطور الأدلة", "حدود التفسير", "قرار المراجع"):
        score.append((label, None))
    for sheet in workbook.worksheets:
        sheet.sheet_view.rightToLeft = True
        for cell in sheet[1]:
            cell.fill = PatternFill("solid", fgColor="102737")
            cell.font = Font(bold=True, color="FFFFFF")
            cell.alignment = Alignment(horizontal="right")
        for column in range(1, sheet.max_column + 1):
            sheet.column_dimensions[get_column_letter(column)].width = 28
    workbook.save(path)
    workbook.close()


def write_exercise(root: Path, item: Exercise, *, workbook: bool = True) -> None:
    (root / f"{item.name}_raw.csv").write_bytes(item.csv_bytes())
    (root / f"{item.name}_corrected.csv").write_bytes(item.csv_bytes(corrected=True))
    (root / f"{item.name}_source_corrections.csv").write_bytes(item.correction_bytes())
    (root / f"{item.name}_scope.json").write_text(json.dumps(item.metadata, indent=2) + "\n", encoding="utf-8")
    (root / f"{item.name}_gold.json").write_text(json.dumps(item.gold(), indent=2) + "\n", encoding="utf-8")
    if workbook:
        manual_workbook(item, root / f"{item.name}_manual.xlsx")
