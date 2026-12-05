"""Bounded, in-memory CSV and XLSX readers for synthetic capacity files."""

import csv
import re
from collections.abc import Generator, Iterator
from contextlib import contextmanager
from io import BytesIO, StringIO
from typing import TypeAlias
from xml.etree.ElementTree import ParseError
from zipfile import BadZipFile, ZIP_DEFLATED, ZIP_STORED, ZipFile
from zlib import error as ZlibError

from defusedxml import ElementTree
from defusedxml.common import DefusedXmlException
from openpyxl import load_workbook
from openpyxl.utils.exceptions import InvalidFileException

from .contracts import ColumnMapping, FileKind, SourceColumns


MAX_BYTES = 1024 * 1024
MAX_ROWS = 1000
MAX_EXPANDED_BYTES = 8 * MAX_BYTES
Cell: TypeAlias = object
SourceRows: TypeAlias = Generator[tuple[int, tuple[Cell, ...]], None, None]

ALLOWED_PART = re.compile(
    r"\[Content_Types\]\.xml|_rels/\.rels|docProps/(?:core|app|custom)\.xml|"
    r"xl/(?:workbook|styles|sharedStrings)\.xml|xl/_rels/workbook\.xml\.rels|"
    r"xl/theme/theme[1-9][0-9]*\.xml|xl/worksheets/sheet[1-9][0-9]*\.xml",
)
SHEET_PART = re.compile(r"xl/worksheets/sheet[1-9][0-9]*\.xml")
CELL_REF = re.compile(r"[A-D]([1-9][0-9]{0,3})")
SPREADSHEET_ERROR = object()


class IntakeError(ValueError):
    def __init__(self, code: str, message: str, status: int = 422):
        super().__init__(message)
        self.code = code
        self.status = status


def file_too_large() -> IntakeError:
    return IntakeError("file_too_large", "Choose a file no larger than 1 MiB.", 413)


def row_limit() -> IntakeError:
    return IntakeError("row_limit", "Use at most 1,000 source rows after the header.")


def unsupported_workbook() -> IntakeError:
    return IntakeError("unsupported_workbook", "Use one plain XLSX sheet without formulas, links or embedded content.")


def csv_rows(content: bytes) -> SourceRows:
    try:
        raw = content.decode("utf-8-sig")
        if "\x00" in raw:
            raise csv.Error
        reader = csv.reader(StringIO(raw, newline=""), strict=True)
        line = 1
        for fields in reader:
            if reader.line_num > MAX_ROWS + 1:
                raise row_limit()
            if len(fields) > 4:
                raise csv.Error
            yield line, tuple(fields)
            line = reader.line_num + 1
    except (csv.Error, UnicodeDecodeError):
        raise IntakeError("malformed_csv", "Use a UTF-8 comma-separated file with four columns and valid quoting.") from None


def check_sheet(root) -> None:
    previous_row = 0
    seen: set[str] = set()
    for element in root.iter():
        tag = element.tag.rpartition("}")[2]
        if tag == "row":
            row = element.get("r", "")
            if not re.fullmatch(r"[1-9][0-9]{0,3}", row) or int(row) > MAX_ROWS + 1:
                raise row_limit()
            if int(row) <= previous_row:
                raise unsupported_workbook()
            previous_row = int(row)
            seen.clear()
        if tag == "c":
            ref = element.get("r", "")
            match = CELL_REF.fullmatch(ref)
            if not previous_row or not match or int(match[1]) != previous_row or ref in seen:
                raise unsupported_workbook()
            seen.add(ref)


def check_archive(buffer: BytesIO) -> None:
    with ZipFile(buffer) as archive:
        entries = archive.infolist()
        names = {entry.filename for entry in entries}
        if len(entries) > 32 or len(names) != len(entries) or sum(entry.file_size for entry in entries) > MAX_EXPANDED_BYTES:
            raise unsupported_workbook()
        if len([name for name in names if SHEET_PART.fullmatch(name)]) != 1:
            raise unsupported_workbook()

        expanded = 0
        for entry in entries:
            if (not ALLOWED_PART.fullmatch(entry.filename) or entry.flag_bits & 1
                    or entry.compress_type not in {ZIP_STORED, ZIP_DEFLATED}):
                raise unsupported_workbook()
            with archive.open(entry) as member:
                blob = member.read(MAX_EXPANDED_BYTES - expanded + 1)
            expanded += len(blob)
            if expanded > MAX_EXPANDED_BYTES:
                raise unsupported_workbook()
            root = ElementTree.fromstring(blob, forbid_dtd=True)
            for element in root.iter():
                tag = element.tag.rpartition("}")[2]
                content_type = element.get("ContentType", "").lower()
                if (
                    tag in {"f", "formula", "formula1", "formula2", "definedName", "externalLink"}
                    or element.get("TargetMode", "").lower() == "external"
                    or "macroenabled" in content_type
                    or "vbaproject" in content_type
                ):
                    raise unsupported_workbook()
            if SHEET_PART.fullmatch(entry.filename):
                check_sheet(root)


def xlsx_rows(content: bytes) -> SourceRows:
    with BytesIO(content) as buffer:
        try:
            check_archive(buffer)
            workbook = load_workbook(buffer, read_only=True, data_only=False, keep_links=False)
            try:
                if len(workbook.worksheets) != 1 or workbook.worksheets[0].sheet_state != "visible":
                    raise unsupported_workbook()
                sheet = workbook.worksheets[0]
                # Ignore the workbook's claimed dimensions. The XML preflight checked actual rows and cells.
                sheet.reset_dimensions()
                for line, cells in enumerate(sheet.iter_rows(max_col=4), 1):
                    if line > MAX_ROWS + 1:
                        raise row_limit()
                    # An Excel error cell must fail domain validation even if its payload resembles a plain value.
                    yield line, tuple(SPREADSHEET_ERROR if cell.data_type == "e" else cell.value for cell in cells)
            finally:
                workbook.close()
        except IntakeError:
            raise
        except (BadZipFile, DefusedXmlException, ParseError, InvalidFileException, OSError, RuntimeError,
                ValueError, KeyError, IndexError, TypeError, AttributeError, OverflowError, ZlibError):
            raise unsupported_workbook() from None


@contextmanager
def mapped_rows(content: bytes, kind: FileKind, mapping: ColumnMapping) -> Iterator[tuple[SourceColumns, SourceRows]]:
    if len(content) > MAX_BYTES:
        raise file_too_large()
    raw_rows = csv_rows(content) if kind == "csv" else xlsx_rows(content)
    try:
        _, header = next(raw_rows, (1, ()))
        names = (mapping.unit, mapping.day, mapping.beds, mapping.occupied)
        if len(header) != 4 or any(not isinstance(cell, str) for cell in header) or set(header) != set(names):
            raise IntakeError("header_mismatch", "The first row must contain exactly the four mapped headers.")
        indices = tuple(header.index(name) for name in names)
        unit, day, beds, occupied = (index + 1 for index in indices)
        columns = SourceColumns(unit=unit, day=day, beds=beds, occupied=occupied)
        rows = (
            (line, tuple(values[index] if index < len(values) else None for index in indices))
            for line, values in raw_rows
            if any(value is not None and value != "" for value in values)
        )
        yield columns, rows
    finally:
        raw_rows.close()
