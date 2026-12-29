"""User accounts: SQLite storage, salted PBKDF2 password hashing, lockout and roles.

Passwords are never stored in plain text. Hashes use PBKDF2-HMAC-SHA256 with a random
per-user salt. After MAX_FAILED wrong passwords an account is locked for LOCK_MINUTES.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import hmac
import os
import re
import secrets
import sqlite3
from pathlib import Path
from typing import Optional

APP_DIR = Path(__file__).resolve().parent.parent
DB_PATH = Path(os.environ.get("FEATURESENSE_DB", APP_DIR / "data" / "featuresense_users.db"))
ITERATIONS = 240_000
MAX_FAILED = 5
LOCK_MINUTES = 5
DEFAULT_ADMIN_PASSWORD = "Admin@12345"
DEMO_PASSWORD = "Demo@12345"
USERNAME_RE = re.compile(r"^[A-Za-z0-9_.-]{3,30}$")
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


# --------------------------------------------------------------------------- db helpers
def _conn() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    c = sqlite3.connect(DB_PATH)
    c.row_factory = sqlite3.Row
    return c


def _now() -> str:
    return dt.datetime.now().isoformat(timespec="seconds")


def hash_password(password: str, salt: Optional[bytes] = None) -> str:
    salt = salt or secrets.token_bytes(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, ITERATIONS)
    return f"pbkdf2_sha256${ITERATIONS}${salt.hex()}${dk.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        algo, iters, salt_hex, hash_hex = stored.split("$")
        dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), bytes.fromhex(salt_hex), int(iters))
        return hmac.compare_digest(dk.hex(), hash_hex)
    except (ValueError, AttributeError):
        return False


def init_db() -> None:
    """Create tables and seed the default admin + demo accounts on first run."""
    with _conn() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL UNIQUE COLLATE NOCASE,
            email TEXT NOT NULL UNIQUE COLLATE NOCASE,
            full_name TEXT NOT NULL,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT 'analyst',
            is_active INTEGER NOT NULL DEFAULT 1,
            must_change INTEGER NOT NULL DEFAULT 0,
            failed_attempts INTEGER NOT NULL DEFAULT 0,
            locked_until TEXT,
            created_at TEXT NOT NULL,
            last_login TEXT
        );
        CREATE TABLE IF NOT EXISTS login_events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT, event TEXT NOT NULL, at TEXT NOT NULL
        );
        """)
        n = c.execute("SELECT COUNT(*) FROM users").fetchone()[0]
        if n == 0:
            admin_pw = os.environ.get("FEATURESENSE_ADMIN_PASSWORD")
            c.execute("INSERT INTO users(username,email,full_name,password_hash,role,must_change,created_at) "
                      "VALUES (?,?,?,?,?,?,?)",
                      ("admin", "admin@featuresense.local", "Administrator",
                       hash_password(admin_pw or DEFAULT_ADMIN_PASSWORD), "admin", 0 if admin_pw else 1, _now()))
            c.execute("INSERT INTO users(username,email,full_name,password_hash,role,created_at) VALUES (?,?,?,?,?,?)",
                      ("demo", "demo@featuresense.local", "Demo Analyst",
                       hash_password(DEMO_PASSWORD), "analyst", _now()))


def _log(c: sqlite3.Connection, username: Optional[str], event: str) -> None:
    c.execute("INSERT INTO login_events(username,event,at) VALUES (?,?,?)", (username, event, _now()))


# --------------------------------------------------------------------------- validation
def validate_password(pw: str) -> Optional[str]:
    if len(pw) < 8:
        return "Password must be at least 8 characters."
    if not re.search(r"[a-z]", pw) or not re.search(r"[A-Z]", pw) or not re.search(r"\d", pw):
        return "Password needs an uppercase letter, a lowercase letter and a digit."
    return None


# --------------------------------------------------------------------------- operations
def register(full_name: str, username: str, email: str, password: str, confirm: str) -> tuple[bool, str]:
    full_name, username, email = full_name.strip(), username.strip(), email.strip()
    if not full_name:
        return False, "Please enter your name."
    if not USERNAME_RE.match(username):
        return False, "Username must be 3–30 characters: letters, digits, '.', '_' or '-'."
    if not EMAIL_RE.match(email):
        return False, "Please enter a valid email address."
    if password != confirm:
        return False, "Passwords do not match."
    err = validate_password(password)
    if err:
        return False, err
    try:
        with _conn() as c:
            c.execute("INSERT INTO users(username,email,full_name,password_hash,role,created_at) VALUES (?,?,?,?,?,?)",
                      (username, email, full_name, hash_password(password), "analyst", _now()))
            _log(c, username, "register")
    except sqlite3.IntegrityError:
        return False, "That username or email is already registered."
    return True, "Account created."


def authenticate(identifier: str, password: str) -> tuple[Optional[dict], str]:
    identifier = identifier.strip()
    with _conn() as c:
        row = c.execute("SELECT * FROM users WHERE username = ? OR email = ?", (identifier, identifier)).fetchone()
        if row is None:
            hash_password(password)  # equalise timing so unknown users are not revealed
            return None, "Incorrect username or password."
        if row["locked_until"] and dt.datetime.fromisoformat(row["locked_until"]) > dt.datetime.now():
            mins = max(1, int((dt.datetime.fromisoformat(row["locked_until"]) - dt.datetime.now()).total_seconds() // 60) + 1)
            return None, f"Too many failed attempts. Try again in about {mins} minute(s)."
        if not row["is_active"]:
            return None, "This account has been deactivated. Contact an administrator."
        if not verify_password(password, row["password_hash"]):
            fails = row["failed_attempts"] + 1
            locked = None
            if fails >= MAX_FAILED:
                locked = (dt.datetime.now() + dt.timedelta(minutes=LOCK_MINUTES)).isoformat(timespec="seconds")
                fails = 0
            c.execute("UPDATE users SET failed_attempts=?, locked_until=? WHERE id=?", (fails, locked, row["id"]))
            _log(c, row["username"], "failed_login")
            return None, "Incorrect username or password."
        c.execute("UPDATE users SET failed_attempts=0, locked_until=NULL, last_login=? WHERE id=?", (_now(), row["id"]))
        _log(c, row["username"], "login")
        return _public(row), ""


def _public(row: sqlite3.Row) -> dict:
    return {k: row[k] for k in ("id", "username", "email", "full_name", "role", "must_change")}


def get_user(user_id: int) -> Optional[dict]:
    with _conn() as c:
        row = c.execute("SELECT * FROM users WHERE id=? AND is_active=1", (user_id,)).fetchone()
        return _public(row) if row else None


def change_password(user_id: int, current: str, new: str, confirm: str) -> tuple[bool, str]:
    if new != confirm:
        return False, "New passwords do not match."
    err = validate_password(new)
    if err:
        return False, err
    with _conn() as c:
        row = c.execute("SELECT * FROM users WHERE id=?", (user_id,)).fetchone()
        if row is None or not verify_password(current, row["password_hash"]):
            return False, "Current password is incorrect."
        if verify_password(new, row["password_hash"]):
            return False, "Choose a password different from the current one."
        c.execute("UPDATE users SET password_hash=?, must_change=0 WHERE id=?", (hash_password(new), user_id))
        _log(c, row["username"], "password_changed")
    return True, "Password updated."


def list_users() -> list[dict]:
    with _conn() as c:
        rows = c.execute("SELECT id,username,email,full_name,role,is_active,created_at,last_login "
                         "FROM users ORDER BY id").fetchall()
        return [dict(r) for r in rows]


def admin_update(actor_id: int, target_id: int, *, role: Optional[str] = None,
                 is_active: Optional[bool] = None, new_password: Optional[str] = None) -> tuple[bool, str]:
    with _conn() as c:
        actor = c.execute("SELECT role FROM users WHERE id=?", (actor_id,)).fetchone()
        target = c.execute("SELECT * FROM users WHERE id=?", (target_id,)).fetchone()
        if not actor or actor["role"] != "admin":
            return False, "Only administrators can do this."
        if not target:
            return False, "User not found."
        if target_id == actor_id and (is_active is False or (role and role != "admin")):
            return False, "You cannot deactivate or demote your own account."
        if role is not None:
            if role not in ("admin", "analyst"):
                return False, "Invalid role."
            c.execute("UPDATE users SET role=? WHERE id=?", (role, target_id))
        if is_active is not None:
            c.execute("UPDATE users SET is_active=? WHERE id=?", (1 if is_active else 0, target_id))
        if new_password is not None:
            err = validate_password(new_password)
            if err:
                return False, err
            c.execute("UPDATE users SET password_hash=?, must_change=1, failed_attempts=0, locked_until=NULL "
                      "WHERE id=?", (hash_password(new_password), target_id))
        _log(c, target["username"], "admin_update")
    return True, "User updated."


def set_password(user_id: int, new_password: str, must_change: bool = False) -> tuple[bool, str]:
    """Set a password directly (used by manage_users.py when you are locked out)."""
    err = validate_password(new_password)
    if err:
        return False, err
    with _conn() as c:
        cur = c.execute("UPDATE users SET password_hash=?, must_change=?, failed_attempts=0, locked_until=NULL "
                        "WHERE id=?", (hash_password(new_password), 1 if must_change else 0, user_id))
        if cur.rowcount == 0:
            return False, "User not found."
    return True, "Password updated."


def recent_events(limit: int = 50) -> list[dict]:
    with _conn() as c:
        return [dict(r) for r in c.execute(
            "SELECT username,event,at FROM login_events ORDER BY id DESC LIMIT ?", (limit,)).fetchall()]
