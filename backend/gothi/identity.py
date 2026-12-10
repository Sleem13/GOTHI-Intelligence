"""Local demonstration identity, sessions and role enforcement."""

import hashlib
import hmac
import os
import re
import secrets
import time
from typing import TYPE_CHECKING, Annotated, Literal
from uuid import uuid4

from argon2 import PasswordHasher
from argon2.exceptions import VerificationError
from fastapi import Request
from pydantic import Field, SecretStr, field_validator

from .audit import record
from .contracts import Contract
if TYPE_CHECKING:
    from .storage import SqliteRuns


Role = Literal["admin", "analyst", "reviewer", "executive"]
Username = Annotated[str, Field(pattern=r"^[a-z][a-z0-9._-]{2,39}$")]
COOKIE = "gothi_session"
SESSION_SECONDS = 8 * 60 * 60
HASHER = PasswordHasher()
TOKEN_FORMAT = re.compile(r"[A-Za-z0-9_-]{43}")
STAFF = ("admin", "analyst", "reviewer")
WRITE = ("admin", "analyst")
REVIEW = ("admin", "reviewer")
ALL = ("admin", "analyst", "reviewer", "executive")


class AccessError(ValueError):
    def __init__(self, status: int, code: str, message: str):
        super().__init__(message)
        self.status, self.code = status, code


class Credentials(Contract):
    username: Username
    password: SecretStr

    @field_validator("password")
    @classmethod
    def bounded_password(cls, password: SecretStr) -> SecretStr:
        if not 1 <= len(password.get_secret_value()) <= 128:
            raise ValueError("Password must be between 1 and 128 characters.")
        return password


class NewUser(Credentials):
    role: Role

    @field_validator("password")
    @classmethod
    def minimum_password(cls, password: SecretStr) -> SecretStr:
        if len(password.get_secret_value()) < 14:
            raise ValueError("Use at least 14 characters.")
        return password


class User(Contract):
    id: str
    username: str
    role: Role
    active: bool


class Session(Contract):
    user: User
    csrf: str


def digest(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def csrf_for(token: str) -> str:
    return hmac.digest(token.encode(), b"gothi-session-csrf-v1", "sha256").hex()


def permit(user: User, *roles: Role) -> User:
    if user.role not in roles:
        raise AccessError(403, "forbidden", "This role cannot perform the requested operation.")
    return user


class Identity:
    def __init__(self, store: "SqliteRuns"):
        self.store = store
        self.dummy_hash: str | None = None

    def initialize(self) -> None:
        self.dummy_hash = HASHER.hash(secrets.token_urlsafe(32))
        username = os.environ.get("GOTHI_BOOTSTRAP_ADMIN")
        password = os.environ.get("GOTHI_BOOTSTRAP_PASSWORD")
        with self.store.transaction(write=True) as db:
            if db.execute("SELECT 1 FROM users").fetchone() or (username is None and password is None):
                return
            try:
                candidate = NewUser(username=username, password=password, role="admin")
            except ValueError:
                raise RuntimeError("Invalid local administrator bootstrap configuration.") from None
            actor = str(uuid4())
            db.execute("INSERT INTO users VALUES(?,?,?,?,1)",
                       (actor, candidate.username, HASHER.hash(candidate.password.get_secret_value()), "admin"))
            record(db, actor, str(uuid4()), "admin.bootstrap", actor)

    def login(self, credentials: Credentials, correlation: str, prior_token: str = "") -> tuple[str, Session]:
        point = int(time.time())
        # A bounded per-account budget and a shared CPU budget apply to failed attempts.
        bucket = "account:" + digest(credentials.username)
        with self.store.transaction(write=True) as db:
            db.execute("DELETE FROM login_limits WHERE window_start <= ?", (point - 300,))
            blocked = db.execute(
                "SELECT 1 FROM login_limits WHERE (bucket=? AND attempts>=6) OR (bucket='global' AND attempts>=40)",
                (bucket,),
            ).fetchone()
            if blocked:
                outcome = "throttled"
            else:
                row = db.execute("SELECT id,username,role,active,password_hash FROM users WHERE username=?",
                                 (credentials.username,)).fetchone()
                password_hash = row[4] if row else self.dummy_hash
                assert password_hash is not None
                try:
                    matches = HASHER.verify(password_hash, credentials.password.get_secret_value())
                except VerificationError:
                    matches = False
                if row and row[3] and matches:
                    user = User(id=row[0], username=row[1], role=row[2], active=True)
                    if HASHER.check_needs_rehash(password_hash):
                        db.execute("UPDATE users SET password_hash=? WHERE id=?",
                                   (HASHER.hash(credentials.password.get_secret_value()), user.id))
                    db.execute("DELETE FROM sessions WHERE expires <= ?", (point,))
                    if TOKEN_FORMAT.fullmatch(prior_token):
                        db.execute("DELETE FROM sessions WHERE digest=?", (digest(prior_token),))
                    db.execute("DELETE FROM login_limits WHERE bucket=?", (bucket,))
                    token = secrets.token_urlsafe(32)
                    db.execute("INSERT INTO sessions VALUES(?,?,?)",
                               (digest(token), user.id, point + SESSION_SECONDS))
                    record(db, user.id, correlation, "auth.login", user.id)
                    return token, Session(user=user, csrf=csrf_for(token))
                outcome = "denied"
                db.executemany(
                    """INSERT INTO login_limits VALUES(?,?,1)
                       ON CONFLICT(bucket) DO UPDATE SET attempts=attempts+1""",
                    [(bucket, point), ("global", point)],
                )
                record(db, None, correlation, "auth.login", outcome=outcome)
                if db.execute(
                    "SELECT 1 FROM login_limits WHERE (bucket=? AND attempts=6) OR (bucket='global' AND attempts=40)",
                    (bucket,),
                ).fetchone():
                    record(db, None, correlation, "auth.throttle_started", outcome="throttled")
        if outcome == "throttled":
            raise AccessError(429, "login_throttled", "Wait before attempting to sign in again.")
        raise AccessError(401, "invalid_credentials", "Invalid username or password.")

    def authorize(self, request: Request) -> tuple[str, User]:
        token = request.cookies.get(COOKIE, "")
        if not TOKEN_FORMAT.fullmatch(token):
            raise AccessError(401, "authentication_required", "Sign in to continue.")
        with self.store.transaction() as db:
            row = db.execute(
                """SELECT users.id,username,role,active FROM sessions JOIN users ON users.id=sessions.user_id
                   WHERE digest=? AND expires>? AND active=1""",
                (digest(token), int(time.time())),
            ).fetchone()
        if not row:
            raise AccessError(401, "authentication_required", "Sign in to continue.")
        if request.method not in {"GET", "HEAD", "OPTIONS"}:
            supplied = request.headers.get("x-gothi-csrf", "").encode("latin-1")
            if not hmac.compare_digest(supplied, csrf_for(token).encode()):
                raise AccessError(403, "csrf_invalid", "Refresh the local session before writing.")
        return token, User(id=row[0], username=row[1], role=row[2], active=bool(row[3]))

    def logout(self, token: str, user: User, correlation: str) -> None:
        with self.store.transaction(write=True) as db:
            db.execute("DELETE FROM sessions WHERE digest=? AND user_id=?", (digest(token), user.id))
            record(db, user.id, correlation, "auth.logout", user.id)

    def list_users(self) -> list[User]:
        with self.store.transaction() as db:
            rows = db.execute("SELECT id,username,role,active FROM users ORDER BY username").fetchall()
        return [User(id=row[0], username=row[1], role=row[2], active=bool(row[3])) for row in rows]

    def add_user(self, form: NewUser, actor: User, correlation: str) -> User:
        user = User(id=str(uuid4()), username=form.username, role=form.role, active=True)
        password_hash = HASHER.hash(form.password.get_secret_value())
        with self.store.transaction(write=True) as db:
            if db.execute("SELECT 1 FROM users WHERE username=?", (form.username,)).fetchone():
                raise AccessError(409, "username_exists", "This username already exists.")
            db.execute("INSERT INTO users VALUES(?,?,?,?,1)", (user.id, user.username, password_hash, user.role))
            record(db, actor.id, correlation, "admin.user_created", user.id, role=user.role)
        return user

    def deactivate(self, user_id: str, actor: User, correlation: str) -> None:
        if user_id == actor.id:
            raise AccessError(409, "self_deactivation", "An administrator cannot deactivate their own account.")
        with self.store.transaction(write=True) as db:
            updated = db.execute("UPDATE users SET active=0 WHERE id=? AND active=1", (user_id,))
            if updated.rowcount != 1:
                raise AccessError(404, "user_not_found", "Active account not found.")
            db.execute("DELETE FROM sessions WHERE user_id=?", (user_id,))
            record(db, actor.id, correlation, "admin.user_deactivated", user_id)
