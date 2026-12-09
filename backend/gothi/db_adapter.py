"""Dialect-aware DB-API helpers supporting SQLite (default) and PostgreSQL serving."""

from __future__ import annotations

import re
import sqlite3
from collections.abc import Iterable, Iterator, Sequence
from contextlib import AbstractContextManager
from pathlib import Path
from typing import Any, Literal, Protocol, runtime_checkable

_IDENT_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
_COL_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*(\.[A-Za-z_][A-Za-z0-9_]*)?$")
_SQL_DIR = Path(__file__).resolve().parent / "sql"
CURRENT_SCHEMA_VERSION = 5


@runtime_checkable
class DbConnection(Protocol):
    def execute(self, sql: str, params: Sequence[Any] = ...) -> Any: ...
    def executemany(self, sql: str, seq_of_params: Iterable[Sequence[Any]]) -> Any: ...


@runtime_checkable
class RunStore(Protocol):
    backend_name: str

    def close(self) -> None: ...
    def schema_version(self, db: Any) -> int: ...
    def transaction(self, *, write: bool = False) -> AbstractContextManager[Any]: ...
    def migrate(self) -> None: ...
    def require_scope(self, actor: str, units: Sequence[str]) -> None: ...


def split_sql_statements(sql_text: str) -> tuple[str, ...]:
    """Split a dialect SQL migration file into executable statements safely."""
    statements: list[str] = []
    buf: list[str] = []
    i = 0
    n = len(sql_text)
    in_single = False
    in_dollar = False
    in_line_comment = False
    while i < n:
        ch = sql_text[i]
        if in_line_comment:
            if ch == "\n":
                in_line_comment = False
                buf.append(ch)
            i += 1
            continue
        if in_dollar:
            if sql_text.startswith("$$", i):
                in_dollar = False
                buf.append("$$")
                i += 2
                continue
            buf.append(ch)
            i += 1
            continue
        if in_single:
            buf.append(ch)
            if ch == "'":
                if i + 1 < n and sql_text[i + 1] == "'":
                    buf.append("'")
                    i += 2
                    continue
                in_single = False
            i += 1
            continue
        if ch == "-" and i + 1 < n and sql_text[i + 1] == "-":
            in_line_comment = True
            i += 2
            continue
        if ch == "'":
            in_single = True
            buf.append(ch)
            i += 1
            continue
        if sql_text.startswith("$$", i):
            in_dollar = True
            buf.append("$$")
            i += 2
            continue
        if ch == ";":
            stmt = "".join(buf).strip()
            if stmt:
                statements.append(stmt)
            buf = []
            i += 1
            continue
        buf.append(ch)
        i += 1
    tail = "".join(buf).strip()
    if tail:
        statements.append(tail)
    return tuple(statements)


def load_sql_migration(dialect: Literal["sqlite", "postgres"], filename: str) -> tuple[str, ...]:
    """Load and parse an explicit dialect-specific SQL migration file."""
    path = _SQL_DIR / dialect / filename
    if not path.is_file():
        raise FileNotFoundError(f"Missing SQL migration file: {path}")
    return split_sql_statements(path.read_text(encoding="utf-8"))


def storage_error_types() -> tuple[type[BaseException], ...]:
    """Return tuple of database/pool error types to map to HTTP 503."""
    errors: list[type[BaseException]] = [sqlite3.Error]
    try:
        import psycopg

        errors.append(psycopg.Error)
    except ImportError:
        pass
    try:
        import psycopg_pool

        for name in ("PoolTimeout", "PoolClosed", "TooManyRequests"):
            cls = getattr(psycopg_pool, name, None)
            if isinstance(cls, type) and issubclass(cls, BaseException) and cls not in errors:
                errors.append(cls)
    except ImportError:
        pass
    return tuple(errors)


def is_postgres(db: Any) -> bool:
    return getattr(db, "dialect", "sqlite") == "postgresql"


def translate_qmark_to_pg(sql: str) -> str:
    """Translate SQLite '?' placeholders outside string literals to psycopg '%s'."""
    out: list[str] = []
    i = 0
    n = len(sql)
    in_single = False
    in_dollar = False
    while i < n:
        ch = sql[i]
        if in_dollar:
            if sql.startswith("$$", i):
                in_dollar = False
                out.append("$$")
                i += 2
                continue
            out.append("%%" if ch == "%" else ch)
            i += 1
            continue
        if in_single:
            if ch == "'":
                if i + 1 < n and sql[i + 1] == "'":
                    out.append("''")
                    i += 2
                    continue
                in_single = False
            out.append("%%" if ch == "%" else ch)
            i += 1
            continue
        if ch == "'":
            in_single = True
            out.append(ch)
            i += 1
        elif sql.startswith("$$", i):
            in_dollar = True
            out.append("$$")
            i += 2
        elif ch == "?":
            out.append("%s")
            i += 1
        elif ch == "%":
            out.append("%%")
            i += 1
        else:
            out.append(ch)
            i += 1
    return "".join(out)


class PgConnection:
    """Thin DB-API adapter presenting sqlite3.Connection-compatible execute/executemany on psycopg 3."""

    dialect = "postgresql"

    def __init__(self, conn: Any):
        self._conn = conn

    def execute(self, sql: str, params: Sequence[Any] = ()):
        translated = translate_qmark_to_pg(sql)
        if params:
            return self._conn.execute(translated, tuple(params))
        return self._conn.execute(translated)

    def executemany(self, sql: str, seq_of_params: Iterable[Sequence[Any]]):
        translated = translate_qmark_to_pg(sql)
        cur = self._conn.cursor()
        cur.executemany(translated, [tuple(row) for row in seq_of_params])
        return cur


def _validate_col(column: str) -> str:
    if not _COL_RE.fullmatch(column):
        raise ValueError(f"Invalid SQL column reference: {column!r}")
    return column


def _validate_path(path: Sequence[str]) -> tuple[str, ...]:
    if not path or any(not _IDENT_RE.fullmatch(part) for part in path):
        raise ValueError(f"Invalid JSON path: {path!r}")
    return tuple(path)


def json_extract_text(db: Any, column: str, path: Sequence[str]) -> str:
    col = _validate_col(column)
    parts = _validate_path(path)
    if is_postgres(db):
        pg_path = "{" + ",".join(parts) + "}"
        return f"(({col}::jsonb) #>> '{pg_path}')"
    sqlite_path = "$." + ".".join(parts)
    return f"json_extract({col}, '{sqlite_path}')"


def json_array_each_sql(db: Any, column: str, path: Sequence[str]) -> str:
    col = _validate_col(column)
    parts = _validate_path(path)
    if is_postgres(db):
        pg_path = "{" + ",".join(parts) + "}"
        return f"SELECT val AS value FROM jsonb_array_elements_text((({col}::jsonb) #> '{pg_path}')) AS _t(val)"
    sqlite_path = "$." + ".".join(parts)
    return f"SELECT value FROM json_each({col}, '{sqlite_path}')"


def json_param_each_sql(db: Any) -> str:
    if is_postgres(db):
        return "SELECT val AS value FROM jsonb_array_elements_text((?)::jsonb) AS _p(val)"
    return "SELECT value FROM json_each(?)"


def run_visible_sql(db: Any, column: str = "summary") -> str:
    col = _validate_col(column)
    if is_postgres(db):
        return (
            f"jsonb_array_length((({col}::jsonb) #> '{{scope,expected_units}}')) > 0 "
            f"AND NOT EXISTS (SELECT 1 FROM jsonb_array_elements_text((({col}::jsonb) #> '{{scope,expected_units}}')) AS _u(val) "
            f"WHERE _u.val NOT IN (SELECT jsonb_array_elements_text((?)::jsonb)))"
        )
    return (
        f"json_array_length({col}, '$.scope.expected_units') > 0 "
        f"AND NOT EXISTS (SELECT 1 FROM json_each({col}, '$.scope.expected_units') "
        f"WHERE value NOT IN (SELECT value FROM json_each(?)))"
    )


def report_visible_sql(db: Any, column: str = "v.snapshot") -> str:
    col = _validate_col(column)
    if is_postgres(db):
        return (
            f"jsonb_array_length((({col}::jsonb) #> '{{run,scope,expected_units}}')) > 0 "
            f"AND NOT EXISTS (SELECT 1 FROM jsonb_array_elements_text((({col}::jsonb) #> '{{run,scope,expected_units}}')) AS _u(val) "
            f"WHERE _u.val NOT IN (SELECT jsonb_array_elements_text((?)::jsonb)))"
        )
    return (
        f"json_array_length({col}, '$.run.scope.expected_units') > 0 "
        f"AND NOT EXISTS (SELECT 1 FROM json_each({col}, '$.run.scope.expected_units') "
        f"WHERE value NOT IN (SELECT value FROM json_each(?)))"
    )
