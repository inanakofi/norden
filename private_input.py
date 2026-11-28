"""Validation and errors shared by the private modules."""

import re
from datetime import date
from decimal import Decimal


class RequestError(Exception):
    def __init__(self, message, status="400 Bad Request"):
        super().__init__(message)
        self.status = status


def text(data, key, limit=100, optional=False):
    value = data.get(key, "")
    if isinstance(value, str):
        value = value.strip()
        if len(value) <= limit and (value or optional) and "\x00" not in value:
            return value
    raise RequestError(f"Enter {key.replace('_', ' ')} using up to {limit} characters.")


def option(data, key, values):
    value = data.get(key)
    if value not in values:
        raise RequestError(f"Choose a valid {key.replace('_', ' ')}.")
    return value


def day(data, key="day", optional=False):
    value = text(data, key, 10, optional)
    if optional and not value:
        return ""
    try:
        parsed = date.fromisoformat(value)
        if parsed.isoformat() == value and 1900 <= parsed.year <= 2199:
            return value
    except ValueError:
        pass
    raise RequestError(f"Choose a valid {key.replace('_', ' ')}.")


def clock(data, key="time"):
    value = text(data, key, 5)
    if not re.fullmatch(r"(?:[01][0-9]|2[0-3]):[0-5][0-9]", value):
        raise RequestError("Choose a valid time.")
    return value


def number(data, key, low, high, places=2):
    value = data.get(key)
    if not isinstance(value, (str, int, float)) or isinstance(value, bool):
        raise RequestError(f"Enter a valid {key.replace('_', ' ')}.")
    value = str(value).strip()
    pattern = rf"[0-9]{{1,9}}(?:\.[0-9]{{1,{places}}})?" if places else r"[0-9]{1,9}"
    if re.fullmatch(pattern, value) and low <= Decimal(value) <= high:
        return Decimal(value)
    raise RequestError(f"Enter {key.replace('_', ' ')} between {low} and {high}.")


def record_id(data, key="id", optional=False):
    value = data.get(key)
    if optional and value is None:
        return None
    if type(value) is int and 1 <= value <= 2**53 - 1:
        return value
    raise RequestError("Choose a valid record.")


def selected(db, table, owner, identity):
    row = db.execute(f"SELECT * FROM {table} WHERE owner_id=? AND id=?", (owner, identity)).fetchone()
    if row is None:
        raise RequestError("Record not found.", "404 Not Found")
    return row


def save(db, table, owner, identity, fields):
    columns = tuple(fields)
    values = tuple(fields.values())
    if identity is None:
        params = ",".join("?" for _ in range(len(columns) + 1))
        return db.execute(f"INSERT INTO {table}(owner_id,{','.join(columns)}) VALUES ({params})", (owner, *values)).lastrowid
    selected(db, table, owner, identity)
    assignments = ",".join(f"{column}=?" for column in columns)
    db.execute(f"UPDATE {table} SET {assignments} WHERE owner_id=? AND id=?", (*values, owner, identity))
    return identity


def remove(db, table, owner, identity):
    selected(db, table, owner, identity)
    db.execute(f"DELETE FROM {table} WHERE owner_id=? AND id=?", (owner, identity))
