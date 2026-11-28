"""Local accounts, one-time setup and invitations, and opaque sessions."""

import hashlib
import re
import secrets
import sqlite3
import threading
import time
from contextlib import closing
from http.cookies import CookieError, SimpleCookie

from private_input import RequestError, record_id, text


SCHEMA = """
CREATE TABLE IF NOT EXISTS accounts (
    id INTEGER PRIMARY KEY, username TEXT NOT NULL UNIQUE, display_name TEXT NOT NULL,
    role TEXT NOT NULL CHECK(role IN ('owner','member')),
    password_hash TEXT, disabled INTEGER NOT NULL DEFAULT 0,
    invite_hash TEXT, invite_expires INTEGER
);
CREATE UNIQUE INDEX IF NOT EXISTS accounts_owner ON accounts(role) WHERE role='owner';
CREATE TABLE IF NOT EXISTS account_sessions (
    token_hash TEXT PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES accounts(id),
    expires INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS account_sessions_user ON account_sessions(user_id);
"""
PASSWORD_ITERATIONS = 600_000
SESSION_SECONDS = 12 * 60 * 60
TOKEN_PATTERN = re.compile(r"[A-Za-z0-9_-]{43}")
DUMMY_HASH = "00000000000000000000000000000000:" + "0" * 64


def digest(token):
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def derivation(password, salt):
    return hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), bytes.fromhex(salt), PASSWORD_ITERATIONS).hex()


def password_hash(data, key="password"):
    password = data.get(key)
    if not isinstance(password, str) or not 15 <= len(password) <= 128:
        raise RequestError("Use a password with 15 to 128 characters.")
    salt = secrets.token_hex(16)
    try:
        return f"{salt}:{derivation(password, salt)}"
    except UnicodeError:
        raise RequestError("The password contains an unsupported character.") from None


def matches_password(candidate, stored):
    if not isinstance(candidate, str) or len(candidate) > 128:
        return False
    salt, expected = (stored or DUMMY_HASH).split(":", 1)
    return secrets.compare_digest(derivation(candidate, salt), expected) and stored is not None


def username(data):
    value = text(data, "username", 40).lower()
    if not re.fullmatch(r"[a-z0-9][a-z0-9_.-]{2,39}", value):
        raise RequestError("Use 3 to 40 letters, digits, periods, hyphens or underscores for the username.")
    return value


def account_info(row):
    return {key: row[key] for key in ("id", "username", "display_name", "role")} if row else None


def owner_exists(db):
    return db.execute("SELECT 1 FROM accounts WHERE role='owner'").fetchone() is not None


def issue_setup_code(app):
    token = secrets.token_urlsafe(32)
    with closing(app.connect()) as db, db:
        db.execute("BEGIN IMMEDIATE")
        if owner_exists(db):
            raise RequestError("The owner account already exists.")
        db.execute("INSERT OR REPLACE INTO settings VALUES ('owner_setup', ?)",
                   (f"{int(time.time()) + 1800}:{digest(token)}",))
    return token


def reset_password(app, name, password):
    name = username({"username": name})
    stored = password_hash({"password": password})
    with closing(app.connect()) as db, db:
        db.execute("BEGIN IMMEDIATE")
        row = db.execute("SELECT id FROM accounts WHERE username=? AND password_hash IS NOT NULL", (name,)).fetchone()
        if not row:
            raise RequestError("An account with that username has not joined Norden.")
        db.execute("UPDATE accounts SET password_hash=? WHERE id=?", (stored, row["id"]))
        db.execute("DELETE FROM account_sessions WHERE user_id=?", (row["id"],))


def cookie_name(secure):
    return "__Host-norden_session" if secure else "norden_session"


def read_session(environ, secure):
    try:
        cookie = SimpleCookie()
        cookie.load(environ.get("HTTP_COOKIE", ""))
        entry = cookie.get(cookie_name(secure))
        return digest(entry.value) if entry and TOKEN_PATTERN.fullmatch(entry.value) else None
    except CookieError:
        return None


def session_cookie(token, secure):
    prefix = f"{cookie_name(secure)}={token}; Path=/; HttpOnly; SameSite=Strict"
    lifetime = SESSION_SECONDS if token else 0
    return f"{prefix}; Max-Age={lifetime}" + ("; Secure" if secure else "")


def find_user(db, token_hash):
    return db.execute(
        "SELECT a.* FROM account_sessions s JOIN accounts a ON a.id=s.user_id "
        "WHERE s.token_hash=? AND s.expires>? AND a.disabled=0",
        (token_hash, int(time.time())),
    ).fetchone() if token_hash else None


def require_user(db, token_hash, owner=False):
    user = find_user(db, token_hash)
    if user is None:
        raise RequestError("Sign in to continue.", "401 Unauthorized")
    if owner and user["role"] != "owner":
        raise RequestError("Only the owner can manage accounts.", "403 Forbidden")
    return user


class AttemptLimiter:
    """Bound credential work and limit attempts even with a reverse proxy."""

    def __init__(self):
        self.lock = threading.Lock()
        self.workers = threading.BoundedSemaphore(2)
        self.attempts = {}

    def check(self, address, action, name):
        now = time.monotonic()
        with self.lock:
            self.attempts = {key: item for key, item in self.attempts.items() if item[1] > now}
            keys = (("address", address, 30), ("action", (action, name), 8))
            for kind, value, limit in keys:
                count, expires = self.attempts.get((kind, value), (0, now + 300))
                if count >= limit:
                    raise RequestError("Too many attempts. Try again in a few minutes.", "429 Too Many Requests")
            if len(self.attempts) > 1024:
                raise RequestError("Too many attempts. Try again in a few minutes.", "429 Too Many Requests")
            for kind, value, _ in keys:
                count, expires = self.attempts.get((kind, value), (0, now + 300))
                self.attempts[kind, value] = (count + 1, expires)


class Accounts:
    def __init__(self):
        self.limiter = AttemptLimiter()

    @staticmethod
    def status(db, token_hash):
        return {"user": account_info(find_user(db, token_hash)), "needs_setup": not owner_exists(db)}

    @staticmethod
    def members(db):
        return [
            {**account_info(row), "disabled": bool(row["disabled"]), "joined": bool(row["joined"])}
            for row in db.execute("SELECT id,username,display_name,role,disabled,password_hash IS NOT NULL AS joined "
                                  "FROM accounts ORDER BY role DESC, username")
        ]

    @staticmethod
    def add_session(db, user_id, old_token):
        now = int(time.time())
        db.execute("DELETE FROM account_sessions WHERE expires<=? OR token_hash=?", (now, old_token))
        token = secrets.token_urlsafe(32)
        db.execute("INSERT INTO account_sessions VALUES (?,?,?)", (digest(token), user_id, now + SESSION_SECONDS))
        return token

    def mutate(self, db, action, data, token_hash, address):
        if action == "logout":
            with db:
                db.execute("DELETE FROM account_sessions WHERE token_hash=?", (token_hash,))
            return {"user": None}, ""
        if action in {"login", "setup", "accept", "password"}:
            return self.credentials(db, action, data, token_hash, address)
        with db:
            db.execute("BEGIN IMMEDIATE")
            require_user(db, token_hash, owner=True)
            if action not in {"invite", "reissue", "disable", "enable"}:
                raise RequestError("Unknown account action.", "404 Not Found")
            if action == "invite":
                try:
                    identity = db.execute("INSERT INTO accounts(username,display_name,role) VALUES (?,?,'member')",
                                          (username(data), text(data, "display_name", 70))).lastrowid
                except sqlite3.IntegrityError:
                    raise RequestError("That username is already in use.", "409 Conflict") from None
            else:
                identity = record_id(data)
            account = db.execute("SELECT * FROM accounts WHERE id=? AND role='member'", (identity,)).fetchone()
            if not account:
                raise RequestError("Member account not found.", "404 Not Found")
            if action in {"disable", "enable"}:
                db.execute("UPDATE accounts SET disabled=? WHERE id=?", (int(action == "disable"), identity))
                db.execute("DELETE FROM account_sessions WHERE user_id=?", (identity,))
                return {"members": self.members(db)}, None
            if account["password_hash"] is not None or account["disabled"]:
                raise RequestError("Invitations are available for active members who haven’t joined.")
            token = secrets.token_urlsafe(32)
            db.execute("UPDATE accounts SET invite_hash=?, invite_expires=? WHERE id=?",
                       (digest(token), int(time.time()) + 86400, identity))
            return {"members": self.members(db), "invitation": token, "username": account["username"]}, None

    def credentials(self, db, action, data, token_hash, address):
        current = require_user(db, token_hash) if action == "password" else None
        name = current["username"] if current else username(data)
        self.limiter.check(address, action, "setup" if action == "setup" else name)
        if not self.limiter.workers.acquire(blocking=False):
            raise RequestError("Sign-in is busy. Try again shortly.", "429 Too Many Requests")
        try:
            if action == "setup":
                return self.setup(db, data, name, token_hash)
            if action == "accept":
                return self.accept(db, data, name, token_hash)
            if action == "login":
                account = db.execute("SELECT * FROM accounts WHERE username=? AND disabled=0", (name,)).fetchone()
                if not matches_password(data.get("password"), account["password_hash"] if account else None):
                    raise RequestError("Username or password is incorrect.", "401 Unauthorized")
                with db:
                    db.execute("BEGIN IMMEDIATE")
                    latest = db.execute("SELECT * FROM accounts WHERE id=? AND disabled=0", (account["id"],)).fetchone()
                    if not latest or latest["password_hash"] != account["password_hash"]:
                        raise RequestError("Sign in again.", "401 Unauthorized")
                    return {"user": account_info(latest)}, self.add_session(db, latest["id"], token_hash)
            if not matches_password(data.get("current_password"), current["password_hash"]):
                raise RequestError("Current password is incorrect.", "401 Unauthorized")
            new_hash = password_hash(data)
            with db:
                db.execute("BEGIN IMMEDIATE")
                current = require_user(db, token_hash)
                db.execute("UPDATE accounts SET password_hash=? WHERE id=?", (new_hash, current["id"]))
                db.execute("DELETE FROM account_sessions WHERE user_id=?", (current["id"],))
                return {"user": account_info(current)}, self.add_session(db, current["id"], None)
        finally:
            self.limiter.workers.release()

    def setup(self, db, data, name, token_hash):
        code = text(data, "code", 43)
        self.verify_setup(db, code)
        stored = password_hash(data)
        with db:
            db.execute("BEGIN IMMEDIATE")
            self.verify_setup(db, code)
            identity = db.execute(
                "INSERT INTO accounts(username,display_name,role,password_hash) VALUES (?,?,'owner',?)",
                (name, text(data, "display_name", 70), stored),
            ).lastrowid
            db.execute("DELETE FROM settings WHERE key='owner_setup'")
            return self.start(db, identity, token_hash)

    @staticmethod
    def verify_setup(db, code):
        row = db.execute("SELECT value FROM settings WHERE key='owner_setup'").fetchone()
        if not owner_exists(db) and row and TOKEN_PATTERN.fullmatch(code):
            expires, expected = row["value"].split(":", 1)
            if int(expires) >= time.time() and secrets.compare_digest(digest(code), expected):
                return
        raise RequestError("The owner setup code is invalid or expired.", "403 Forbidden")

    def accept(self, db, data, name, token_hash):
        code = text(data, "code", 43)
        account = db.execute("SELECT * FROM accounts WHERE username=?", (name,)).fetchone()
        if not self.valid_invite(account, code):
            raise RequestError("The invitation is invalid or expired.", "403 Forbidden")
        stored = password_hash(data)
        with db:
            db.execute("BEGIN IMMEDIATE")
            account = db.execute("SELECT * FROM accounts WHERE id=?", (account["id"],)).fetchone()
            if not self.valid_invite(account, code):
                raise RequestError("The invitation is invalid or expired.", "403 Forbidden")
            db.execute("UPDATE accounts SET password_hash=?,invite_hash=NULL,invite_expires=NULL WHERE id=?",
                       (stored, account["id"]))
            return self.start(db, account["id"], token_hash)

    @staticmethod
    def valid_invite(account, code):
        return (account and not account["disabled"] and account["password_hash"] is None
                and account["invite_hash"] and account["invite_expires"] >= time.time()
                and TOKEN_PATTERN.fullmatch(code) and secrets.compare_digest(digest(code), account["invite_hash"]))

    def start(self, db, identity, token_hash):
        row = db.execute("SELECT * FROM accounts WHERE id=?", (identity,)).fetchone()
        return {"user": account_info(row)}, self.add_session(db, identity, token_hash)
