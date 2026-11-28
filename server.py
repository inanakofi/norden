import argparse
import getpass
import ipaddress
import json
import os
import secrets
import shutil
import socket
import sqlite3
import subprocess
import threading
import time
import traceback
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import accounts
import finance
import health
from calendar_export import encode_calendar
from private_input import RequestError, day as private_day


AISLES = ("Produce", "Dairy & eggs", "Bakery", "Pantry", "Meat & fish", "Frozen", "Household", "Other")
MEAL_SLOTS = ("Breakfast", "Lunch", "Dinner")
DEVICE_TYPES = ("Router", "Printer", "Service", "Other")
EVENT_TYPES = ("Appointment", "Bin day", "Delivery", "Renewal", "Other")
PANTRY_TYPES = ("Leftover", "Opened", "Freezer")
REFERENCE_TYPES = ("Bins & recycling", "Appliances", "Filters & parts", "Maintenance", "Other")
PRIVATE_NETWORKS = tuple(map(ipaddress.ip_network, ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")))
BODY_LIMIT = 65536
HISTORY_PAGE_SIZE = 100
DEFAULT_SERVER_NAME = "Norden server"
GETPROP = Path("/system/bin/getprop")
GENERIC_HOST_NAMES = {"android", "localhost", "localhost.localdomain", "localhost6", "localhost6.localdomain6", "unknown", "(none)"}

SCHEMA = """
CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS groceries (
    id INTEGER PRIMARY KEY, name TEXT NOT NULL, quantity TEXT NOT NULL, aisle TEXT NOT NULL,
    done INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS recipes (
    id INTEGER PRIMARY KEY, name TEXT NOT NULL, minutes INTEGER NOT NULL, servings INTEGER NOT NULL,
    ingredients TEXT NOT NULL, instructions TEXT NOT NULL, style TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS meals (
    id INTEGER PRIMARY KEY, day TEXT NOT NULL, slot TEXT NOT NULL,
    recipe_id INTEGER NOT NULL REFERENCES recipes(id) ON DELETE CASCADE,
    UNIQUE(day, slot)
);
CREATE TABLE IF NOT EXISTS chores (
    id INTEGER PRIMARY KEY, name TEXT NOT NULL, category TEXT NOT NULL, due TEXT NOT NULL,
    repeat_days INTEGER NOT NULL, notes TEXT NOT NULL, finished INTEGER NOT NULL DEFAULT 0,
    archived INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS completions (
    id INTEGER PRIMARY KEY, chore_id INTEGER NOT NULL REFERENCES chores(id),
    name TEXT NOT NULL, completed_at TEXT NOT NULL, due TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS devices (
    id INTEGER PRIMARY KEY, name TEXT NOT NULL, kind TEXT NOT NULL, address TEXT NOT NULL,
    port INTEGER, builtin INTEGER NOT NULL DEFAULT 0, status TEXT NOT NULL DEFAULT 'pending',
    checked_at TEXT, latency INTEGER
);
CREATE TABLE IF NOT EXISTS grocery_purchases (
    id INTEGER PRIMARY KEY, grocery_id INTEGER UNIQUE REFERENCES groceries(id) ON DELETE SET NULL,
    name TEXT NOT NULL, quantity TEXT NOT NULL, aisle TEXT NOT NULL, bought_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS household_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, kind TEXT NOT NULL, day TEXT NOT NULL,
    start_time TEXT NOT NULL, repeat TEXT NOT NULL, reminder INTEGER NOT NULL, notes TEXT NOT NULL, updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS pantry (
    id INTEGER PRIMARY KEY, name TEXT NOT NULL, quantity TEXT NOT NULL, kind TEXT NOT NULL,
    use_by TEXT NOT NULL, notes TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS reference_entries (
    id INTEGER PRIMARY KEY, name TEXT NOT NULL, kind TEXT NOT NULL, notes TEXT NOT NULL, updated_at TEXT NOT NULL
);
"""

MIGRATIONS = {
    "chores": {"assignee": "TEXT NOT NULL DEFAULT ''", "snoozed_until": "TEXT"},
    "completions": {"outcome": "TEXT NOT NULL DEFAULT 'completed'", "assignee": "TEXT NOT NULL DEFAULT ''"},
    "meals": {"prep_day": "TEXT", "prepped": "INTEGER NOT NULL DEFAULT 0"},
    "recipes": {"catalog_key": "TEXT", "prep": "TEXT NOT NULL DEFAULT ''"},
    "subscriptions": {"anchor_day": "INTEGER"},
}


def field(data, key, maximum, required=True):
    value = data.get(key, "")
    if not isinstance(value, str):
        raise RequestError(f"{key.replace('_', ' ').capitalize()} must be text.")
    value = value.strip()
    if len(value) > maximum or (required and not value):
        raise RequestError(f"Enter {key.replace('_', ' ')} using up to {maximum} characters.")
    return value


def integer(data, key, minimum, maximum):
    value = data.get(key)
    if type(value) is not int or not minimum <= value <= maximum:
        raise RequestError(f"{key.replace('_', ' ').capitalize()} must be between {minimum} and {maximum}.")
    return value


def choice(data, key, values):
    value = data.get(key)
    if value not in values:
        raise RequestError(f"Choose a valid {key}.")
    return value


def calendar_date(data, key):
    value = data.get(key)
    try:
        parsed = date.fromisoformat(value)
    except (TypeError, ValueError):
        raise RequestError("Choose a valid date.") from None
    if parsed.isoformat() != value or not 2000 <= parsed.year <= 2100:
        raise RequestError("Choose a date between 2000 and 2100.")
    return parsed


def utc_now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def ingredient(name, quantity, aisle):
    return {"name": name, "quantity": quantity, "aisle": aisle}


def groceries_values(data):
    return (field(data, "name", 90), field(data, "quantity", 40, False), choice(data, "aisle", AISLES))


def recipe_values(data):
    items = data.get("ingredients")
    if not isinstance(items, list) or not 1 <= len(items) <= 40 or not all(isinstance(item, dict) for item in items):
        raise RequestError("Add between 1 and 40 ingredients.")
    items = [ingredient(*groceries_values(item)) for item in items]
    return (
        field(data, "name", 90), integer(data, "minutes", 1, 1440), integer(data, "servings", 1, 100),
        json.dumps(items, ensure_ascii=False), field(data, "instructions", 8000, False),
        choice(data, "style", ("leaf", "sun", "clay")), field(data, "prep", 500, False),
    )


def chore_values(data):
    return (
        field(data, "name", 90), choice(data, "category", ("Home", "Plants", "Maintenance", "Subscriptions", "Other")),
        calendar_date(data, "due").isoformat(), integer(data, "repeat_days", 0, 3650),
        field(data, "notes", 1000, False),
        field(data, "assignee", 70, False),
    )


def find_row(db, statement, args):
    row = db.execute(statement, args).fetchone()
    if row is None:
        raise RequestError("This entry is no longer available. Refresh and try again.", "404 Not Found")
    return row


def update_existing(db, statement, args):
    if db.execute(statement, args).rowcount != 1:
        raise RequestError("This entry is no longer available. Refresh and try again.", "404 Not Found")


def usable_host_name(value):
    name = " ".join(value.split())
    return name if name and name.isprintable() and name.casefold().rstrip(".") not in GENERIC_HOST_NAMES else ""


def android_property(key):
    try:
        result = subprocess.run(
            [str(GETPROP), key], capture_output=True, text=True, encoding="utf-8", check=True, timeout=1,
        )
    except (OSError, UnicodeError, subprocess.SubprocessError):
        return ""
    return usable_host_name(result.stdout)


def server_display_name():
    custom = " ".join(os.environ.get("NORDEN_SERVER_NAME", "").split())
    if custom and custom.isprintable():
        return custom

    if GETPROP.is_file():
        market_name = android_property("ro.product.marketname") or android_property("ro.product.vendor.marketname")
        if market_name:
            return market_name
        model = android_property("ro.product.model")
        if not model:
            return DEFAULT_SERVER_NAME
        maker = android_property("ro.product.manufacturer") or android_property("ro.product.brand")
        if not maker or model.casefold() == maker.casefold() or model.casefold().startswith(f"{maker.casefold()} "):
            return model
        return f"{maker} {model}"

    try:
        return usable_host_name(socket.gethostname()) or DEFAULT_SERVER_NAME
    except (OSError, UnicodeError):
        return DEFAULT_SERVER_NAME


class Norden:
    def __init__(self, path, lan, router, public_hosts=(), require_https=False, monitor_lan=True):
        self.path = Path(path)
        self.lan = ipaddress.IPv4Network(lan)
        if not any(self.lan.subnet_of(private) for private in PRIVATE_NETWORKS):
            raise ValueError("The device network must be a private IPv4 subnet.")
        self.router = self.local_address(router)
        self.server_name = server_display_name()
        self.csrf = secrets.token_urlsafe(32)
        self.accounts = accounts.Accounts()
        self.public_hosts = {host.strip().lower() for host in public_hosts if host.strip()}
        self.require_https = require_https
        self.monitor_lan = monitor_lan
        root = Path(__file__).resolve().parent
        catalog = root / "dist" / "recipe-catalog.json"
        if not catalog.exists():
            catalog = root / "public" / "recipe-catalog.json"
        self.catalog = {item["key"]: item for item in json.loads(catalog.read_text(encoding="utf-8"))["recipes"]}
        self.check_lock = threading.Lock()
        self.last_check = 0.0
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with closing(self.connect()) as db, db:
            db.execute("PRAGMA journal_mode = WAL")
            db.executescript(SCHEMA + accounts.SCHEMA + finance.SCHEMA + health.SCHEMA)
            db.execute("BEGIN IMMEDIATE")
            for table, columns in MIGRATIONS.items():
                present = {row["name"] for row in db.execute(f"PRAGMA table_info({table})")}
                for name, spec in columns.items():
                    if name not in present:
                        db.execute(f"ALTER TABLE {table} ADD COLUMN {name} {spec}")
            db.execute("CREATE UNIQUE INDEX IF NOT EXISTS recipes_catalog_key ON recipes(catalog_key)")
            db.execute("INSERT OR IGNORE INTO settings VALUES ('calendar_uid', ?)", (secrets.token_hex(12),))
            if not db.execute("SELECT 1 FROM settings WHERE key = 'initialized'").fetchone():
                self.seed(db)
                db.execute("INSERT INTO settings VALUES ('initialized', '1')")
            db.execute(
                "UPDATE devices SET address = ?, status = 'pending', checked_at = NULL, latency = NULL "
                "WHERE builtin = 1 AND kind = 'Router' AND address <> ?",
                (self.router, self.router),
            )

    def connect(self):
        db = sqlite3.connect(self.path, timeout=5)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys = ON")
        return db

    def local_address(self, value):
        try:
            address = ipaddress.IPv4Address(value)
        except (ValueError, TypeError):
            raise RequestError("Enter an IPv4 address, such as 192.168.0.25.") from None
        if address not in self.lan or address in (self.lan.network_address, self.lan.broadcast_address):
            raise RequestError(f"Choose a device on the local network ({self.lan}).")
        return str(address)

    def seed(self, db):
        today = date.today()
        db.executemany("INSERT INTO groceries(name, quantity, aisle, done) VALUES (?, ?, ?, ?)", [
            ("Oat milk", "1 carton", "Dairy & eggs", 0),
            ("Baby spinach", "1 bag", "Produce", 0),
            ("Lemons", "3", "Produce", 0),
            ("Sourdough", "1 loaf", "Bakery", 1),
        ])
        starters = [
            ("Lemon herb chicken", 35, 4, [
                ingredient("Chicken thighs", "600 g", "Meat & fish"), ingredient("Lemons", "2", "Produce"),
                ingredient("Baby spinach", "1 bag", "Produce"), ingredient("Olive oil", "2 tbsp", "Pantry"),
            ], "Heat the oven to 220°C. Toss the chicken with lemon juice, olive oil, salt, and herbs. Roast until the thickest piece reaches 74°C. Serve over wilted spinach.", "leaf"),
            ("Roasted tomato toast", 25, 2, [
                ingredient("Cherry tomatoes", "300 g", "Produce"), ingredient("Sourdough", "4 slices", "Bakery"),
                ingredient("Ricotta", "150 g", "Dairy & eggs"),
            ], "Roast the tomatoes at 220°C with olive oil and salt for 18 minutes. Toast the bread, spread with ricotta, and spoon the tomatoes over it.", "clay"),
            ("Ginger sesame noodles", 20, 2, [
                ingredient("Noodles", "200 g", "Pantry"), ingredient("Broccoli", "1 head", "Produce"),
                ingredient("Fresh ginger", "1 piece", "Produce"), ingredient("Sesame oil", "1 tbsp", "Pantry"),
            ], "Cook the noodles and blanch the broccoli. Whisk grated ginger with sesame oil and soy sauce. Toss everything together while warm.", "sun"),
        ]
        recipe_ids = [
            db.execute("INSERT INTO recipes(name, minutes, servings, ingredients, instructions, style) VALUES (?, ?, ?, ?, ?, ?)",
                       (name, minutes, servings, json.dumps(items), instructions, style)).lastrowid
            for name, minutes, servings, items, instructions, style in starters
        ]
        db.execute("INSERT INTO meals(day, slot, recipe_id) VALUES (?, 'Dinner', ?)", (today.isoformat(), recipe_ids[0]))
        db.executemany("INSERT INTO chores(name, category, due, repeat_days, notes) VALUES (?, ?, ?, ?, ?)", [
            ("Water the plants", "Plants", today.isoformat(), 7, "Check the soil before watering."),
            ("Change the air filter", "Maintenance", (today + timedelta(days=3)).isoformat(), 90, ""),
            ("Review subscriptions", "Subscriptions", (today + timedelta(days=8)).isoformat(), 30, ""),
        ])
        db.executemany("INSERT INTO devices(name, kind, address, port, builtin) VALUES (?, ?, ?, ?, 1)", [
            ("Home router", "Router", self.router, None), ("Norden web server", "Service", "127.0.0.1", 8080),
            ("OpenSSH / SFTP", "Service", "127.0.0.1", 8022), ("Syncthing", "Service", "127.0.0.1", 22000),
        ])

    def snapshot(self, db):
        def rows(query):
            return [dict(row) for row in db.execute(query)]

        recipes = rows("SELECT * FROM recipes ORDER BY id DESC")
        for recipe in recipes:
            recipe["ingredients"] = json.loads(recipe["ingredients"])
        return {
            "csrf": self.csrf,
            "lan": str(self.lan),
            "monitor_lan": self.monitor_lan,
            "server_name": self.server_name,
            "groceries": rows("SELECT * FROM groceries ORDER BY done, id DESC"),
            "recipes": recipes,
            "meals": rows("SELECT * FROM meals ORDER BY day, id"),
            "chores": rows("SELECT * FROM chores WHERE archived = 0 ORDER BY finished, COALESCE(snoozed_until, due), id"),
            "history": self.history(db),
            "devices": rows("SELECT * FROM devices ORDER BY builtin DESC, id"),
            "events": rows("SELECT * FROM household_events ORDER BY day, start_time, id"),
            "pantry": rows("SELECT * FROM pantry ORDER BY use_by, id DESC"),
            "reference": rows("SELECT * FROM reference_entries ORDER BY updated_at DESC, id DESC"),
            "suggestions": rows("""
                WITH ranked AS (
                    SELECT name, quantity, aisle, id,
                           COUNT(*) OVER (PARTITION BY LOWER(name)) AS purchases,
                           ROW_NUMBER() OVER (PARTITION BY LOWER(name) ORDER BY id DESC) AS recent
                    FROM grocery_purchases
                    WHERE grocery_id IS NULL
                )
                SELECT name, quantity, aisle, purchases FROM ranked
                WHERE recent = 1 AND NOT EXISTS (
                    SELECT 1 FROM groceries g WHERE LOWER(g.name) = LOWER(ranked.name) AND g.done = 0
                )
                ORDER BY purchases DESC, id DESC LIMIT 8
            """),
        }

    @staticmethod
    def history(db, before=None):
        if before is None:
            result = db.execute("SELECT * FROM completions ORDER BY id DESC LIMIT ?", (HISTORY_PAGE_SIZE,))
        else:
            result = db.execute("SELECT * FROM completions WHERE id < ? ORDER BY id DESC LIMIT ?", (before, HISTORY_PAGE_SIZE))
        return [dict(row) for row in result]

    def mutate(self, db, action, data):
        item_id = None
        if "id" in data:
            item_id = integer(data, "id", 1, 2**53 - 1)
        if action == "grocery.save":
            values = groceries_values(data)
            if item_id is None:
                db.execute("INSERT INTO groceries(name, quantity, aisle) VALUES (?, ?, ?)", values)
            else:
                update_existing(db, "UPDATE groceries SET name = ?, quantity = ?, aisle = ? WHERE id = ?", (*values, item_id))
                db.execute("UPDATE grocery_purchases SET name=?,quantity=?,aisle=? WHERE grocery_id=?", (*values, item_id))
        elif action == "grocery.toggle":
            done = data.get("done")
            if type(done) is not bool:
                raise RequestError("A grocery item must be checked or unchecked.")
            item = find_row(db, "SELECT * FROM groceries WHERE id = ?", (item_id,))
            db.execute("UPDATE groceries SET done = ? WHERE id = ?", (done, item_id))
            if done and not item["done"]:
                db.execute("INSERT OR IGNORE INTO grocery_purchases(grocery_id,name,quantity,aisle,bought_at) VALUES (?,?,?,?,?)",
                           (item_id, item["name"], item["quantity"], item["aisle"], utc_now()))
            elif not done:
                db.execute("DELETE FROM grocery_purchases WHERE grocery_id = ?", (item_id,))
        elif action == "grocery.delete":
            db.execute("DELETE FROM grocery_purchases WHERE grocery_id = ?", (item_id,))
            db.execute("DELETE FROM groceries WHERE id = ?", (item_id,))
        elif action == "grocery.clear":
            trip_day = calendar_date(data, "day").isoformat() if "day" in data else date.today().isoformat()
            count = db.execute("DELETE FROM groceries WHERE done = 1").rowcount
            if count:
                identity = db.execute("INSERT INTO shopping_trips(day,item_count) VALUES (?,?)", (trip_day, count)).lastrowid
                return {"trip_id": identity}
        elif action == "recipe.save":
            values = recipe_values(data)
            if item_id is None:
                db.execute("INSERT INTO recipes(name, minutes, servings, ingredients, instructions, style, prep) VALUES (?, ?, ?, ?, ?, ?, ?)", values)
            else:
                update_existing(db, "UPDATE recipes SET name=?, minutes=?, servings=?, ingredients=?, instructions=?, style=?, prep=? WHERE id=?", (*values, item_id))
        elif action == "recipe.delete":
            db.execute("DELETE FROM recipes WHERE id = ?", (item_id,))
        elif action == "recipe.shop":
            recipe = find_row(db, "SELECT ingredients FROM recipes WHERE id = ?", (item_id,))
            return {"added": self.shop(db, json.loads(recipe["ingredients"]))}
        elif action in ("catalog.save", "catalog.shop"):
            key = field(data, "key", 100)
            recipe = self.catalog.get(key)
            if recipe is None:
                raise RequestError("This catalog recipe is unavailable.", "404 Not Found")
            if action == "catalog.shop":
                return {"added": self.shop(db, recipe["ingredients"])}
            db.execute(
                "INSERT INTO recipes(name, minutes, servings, ingredients, instructions, style, prep, catalog_key) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?) ON CONFLICT(catalog_key) DO NOTHING",
                (*recipe_values(recipe), key),
            )
            return {"recipe_id": db.execute("SELECT id FROM recipes WHERE catalog_key = ?", (key,)).fetchone()[0]}
        elif action == "meal.save":
            day = calendar_date(data, "day").isoformat()
            prep_day = calendar_date(data, "prep_day").isoformat() if data.get("prep_day") else None
            if prep_day is not None and prep_day > day:
                raise RequestError("Choose a prep date on or before the meal date.")
            slot = choice(data, "slot", MEAL_SLOTS)
            recipe_id = integer(data, "recipe_id", 1, 2**53 - 1)
            find_row(db, "SELECT id FROM recipes WHERE id = ?", (recipe_id,))
            if item_id is None:
                created = db.execute(
                    "INSERT INTO meals(day, slot, recipe_id, prep_day) VALUES (?, ?, ?, ?) ON CONFLICT(day, slot) DO NOTHING",
                    (day, slot, recipe_id, prep_day),
                )
                if not created.rowcount:
                    raise RequestError("That meal slot is already planned. Edit the existing meal or choose another slot.", "409 Conflict")
            else:
                find_row(db, "SELECT id FROM meals WHERE id = ?", (item_id,))
                if db.execute("SELECT 1 FROM meals WHERE day = ? AND slot = ? AND id <> ?", (day, slot, item_id)).fetchone():
                    raise RequestError("That meal slot is already planned. Choose a different date or meal.", "409 Conflict")
                db.execute(
                    "UPDATE meals SET day = ?, slot = ?, prep_day = ?, "
                    "prepped = CASE WHEN recipe_id = ? THEN prepped ELSE 0 END, recipe_id = ? WHERE id = ?",
                    (day, slot, prep_day, recipe_id, recipe_id, item_id),
                )
        elif action == "meal.prep":
            prepped = data.get("prepped")
            if type(prepped) is not bool:
                raise RequestError("Select whether the prep is done.")
            find_row(db, "SELECT id FROM meals WHERE id = ?", (item_id,))
            db.execute("UPDATE meals SET prepped = ? WHERE id = ?", (prepped, item_id))
        elif action == "meal.delete":
            db.execute("DELETE FROM meals WHERE id = ?", (item_id,))
        elif action == "chore.save":
            values = chore_values(data)
            if item_id is None:
                db.execute("INSERT INTO chores(name, category, due, repeat_days, notes, assignee) VALUES (?, ?, ?, ?, ?, ?)", values)
            else:
                update_existing(db,
                                "UPDATE chores SET name=?, category=?, snoozed_until=CASE WHEN due=? THEN snoozed_until END, "
                                "due=?, repeat_days=?, notes=?, assignee=? WHERE id=? AND archived=0",
                                (*values[:3], *values[2:], item_id))
        elif action == "chore.archive":
            db.execute("UPDATE chores SET archived = 1 WHERE id = ?", (item_id,))
        elif action in ("chore.complete", "chore.skip", "chore.snooze"):
            chore = find_row(db, "SELECT * FROM chores WHERE id = ? AND archived = 0", (item_id,))
            expected = calendar_date(data, "due")
            if chore["finished"] or expected.isoformat() != chore["due"]:
                raise RequestError("This occurrence has already changed. Refresh the list.", "409 Conflict")
            if action == "chore.snooze":
                target = calendar_date(data, "until")
                if target.isoformat() <= (chore["snoozed_until"] or chore["due"]):
                    raise RequestError("Choose a date after this occurrence is due.")
                db.execute("UPDATE chores SET snoozed_until = ? WHERE id = ?", (target.isoformat(), item_id))
                return {}
            skipping = action == "chore.skip"
            interval = chore["repeat_days"]
            if skipping and not interval:
                raise RequestError("Only recurring chores can skip an occurrence.")
            done_on = calendar_date(data, "day")
            db.execute("INSERT INTO completions(chore_id, name, completed_at, due, outcome, assignee) VALUES (?, ?, ?, ?, ?, ?)",
                       (item_id, chore["name"], utc_now(), expected.isoformat(),
                        "skipped" if skipping else "completed", chore["assignee"]))
            if interval:
                steps = 1 if skipping else max(1, (done_on - expected).days // interval + 1)
                next_due = expected + timedelta(days=interval * steps)
                db.execute("UPDATE chores SET due = ?, snoozed_until = NULL WHERE id = ?", (next_due.isoformat(), item_id))
            else:
                db.execute("UPDATE chores SET finished = 1, snoozed_until = NULL WHERE id = ?", (item_id,))
        elif action.startswith(("event.", "pantry.", "reference.")):
            self.update_household(db, action, data, item_id)
        elif action == "device.save":
            if not self.monitor_lan:
                raise RequestError("Local network monitoring is disabled on this server.", "403 Forbidden")
            address = self.local_address(field(data, "address", 15))
            mode = choice(data, "mode", ("ping", "tcp"))
            port = integer(data, "port", 1, 65535) if mode == "tcp" else None
            values = (field(data, "name", 90), choice(data, "kind", DEVICE_TYPES), address, port)
            if item_id is None:
                if db.execute("SELECT COUNT(*) FROM devices").fetchone()[0] >= 16:
                    raise RequestError("Norden can monitor up to 16 devices.")
                db.execute("INSERT INTO devices(name, kind, address, port) VALUES (?, ?, ?, ?)", values)
            else:
                update_existing(db, "UPDATE devices SET name=?, kind=?, address=?, port=?, status='pending', checked_at=NULL, latency=NULL WHERE id=? AND builtin=0", (*values, item_id))
        elif action == "device.delete":
            db.execute("DELETE FROM devices WHERE id = ? AND builtin = 0", (item_id,))
        else:
            raise RequestError("Unknown action.", "404 Not Found")
        return {}

    @staticmethod
    def shop(db, ingredients):
        present = {(row["name"].casefold(), row["quantity"].casefold()) for row in
                   db.execute("SELECT name, quantity FROM groceries WHERE done = 0")}
        added = 0
        for item in ingredients:
            key = (item["name"].casefold(), item["quantity"].casefold())
            if key not in present:
                db.execute("INSERT INTO groceries(name, quantity, aisle) VALUES (?, ?, ?)", groceries_values(item))
                present.add(key)
                added += 1
        return added

    @staticmethod
    def update_household(db, action, data, item_id):
        if action == "event.save":
            start = field(data, "start_time", 5, False)
            if start:
                try:
                    if datetime.strptime(start, "%H:%M").strftime("%H:%M") != start:
                        raise ValueError
                except ValueError:
                    raise RequestError("Choose a valid start time.") from None
            values = (
                field(data, "name", 100), choice(data, "kind", EVENT_TYPES), calendar_date(data, "day").isoformat(),
                start, choice(data, "repeat", ("none", "weekly", "monthly", "yearly")),
                choice(data, "reminder", (0, 30, 1440)), field(data, "notes", 1500, False), utc_now(),
            )
            if item_id is None:
                db.execute("INSERT INTO household_events(name,kind,day,start_time,repeat,reminder,notes,updated_at) VALUES (?,?,?,?,?,?,?,?)", values)
            else:
                update_existing(db, "UPDATE household_events SET name=?,kind=?,day=?,start_time=?,repeat=?,reminder=?,notes=?,updated_at=? WHERE id=?", (*values, item_id))
        elif action == "pantry.save":
            values = (
                field(data, "name", 90), field(data, "quantity", 40, False), choice(data, "kind", PANTRY_TYPES),
                calendar_date(data, "use_by").isoformat() if data.get("use_by") else "", field(data, "notes", 500, False),
            )
            if item_id is None:
                db.execute("INSERT INTO pantry(name,quantity,kind,use_by,notes) VALUES (?,?,?,?,?)", values)
            else:
                update_existing(db, "UPDATE pantry SET name=?,quantity=?,kind=?,use_by=?,notes=? WHERE id=?", (*values, item_id))
        elif action == "reference.save":
            values = (field(data, "name", 100), choice(data, "kind", REFERENCE_TYPES), field(data, "notes", 4000), utc_now())
            if item_id is None:
                db.execute("INSERT INTO reference_entries(name,kind,notes,updated_at) VALUES (?,?,?,?)", values)
            else:
                update_existing(db, "UPDATE reference_entries SET name=?,kind=?,notes=?,updated_at=? WHERE id=?", (*values, item_id))
        elif action == "event.delete":
            db.execute("DELETE FROM household_events WHERE id = ?", (item_id,))
        elif action == "pantry.delete":
            db.execute("DELETE FROM pantry WHERE id = ?", (item_id,))
        elif action == "reference.delete":
            db.execute("DELETE FROM reference_entries WHERE id = ?", (item_id,))
        else:
            raise RequestError("Unknown action.", "404 Not Found")

    def probe(self, device):
        start = time.monotonic()
        status = "unreachable"
        address, port = device["address"], device["port"]
        try:
            if not device["builtin"]:
                self.local_address(address)
            if port is not None:
                with socket.create_connection((address, port), timeout=1.2):
                    status = "online"
            elif ping := ("/system/bin/ping" if os.path.isfile("/system/bin/ping") else shutil.which("ping")):
                flags = ["-n", "1", "-w", "900"] if os.name == "nt" else ["-c", "1", "-W", "1"]
                result = subprocess.run([ping, *flags, address], capture_output=True, timeout=1.6, check=False)
                if result.returncode == 0:
                    status = "online"
                elif b"permitted" in result.stderr or b"denied" in result.stderr:
                    status = "unavailable"
            else:
                status = "unavailable"
        except RequestError:
            status = "unavailable"
        except (OSError, subprocess.TimeoutExpired):
            pass
        latency = max(1, round((time.monotonic() - start) * 1000)) if status == "online" else None
        return (status, utc_now(), latency, device["id"], address, port)

    def refresh_network(self):
        if not self.check_lock.acquire(blocking=False):
            return
        try:
            if time.monotonic() - self.last_check < 5:
                return
            with closing(self.connect()) as db:
                devices = [dict(row) for row in db.execute("SELECT * FROM devices ORDER BY id")]
            if self.monitor_lan:
                with ThreadPoolExecutor(max_workers=4) as pool:
                    results = list(pool.map(self.probe, devices))
            else:
                results = [("unavailable", utc_now(), None, row["id"], row["address"], row["port"]) for row in devices]
            with closing(self.connect()) as db, db:
                db.executemany(
                    "UPDATE devices SET status = ?, checked_at = ?, latency = ? WHERE id = ? AND address = ? AND port IS ?",
                    results,
                )
            self.last_check = time.monotonic()
        finally:
            self.check_lock.release()

    def monitor(self):
        while True:
            try:
                self.refresh_network()
            except sqlite3.Error:
                traceback.print_exc()
            time.sleep(60)

    def check_host(self, environ):
        host = environ.get("HTTP_HOST", "")
        try:
            hostname = urlsplit("//" + host).hostname
            if hostname not in self.public_hosts and hostname not in {"localhost", "127.0.0.1"}:
                self.local_address(hostname)
        except (TypeError, ValueError, RequestError):
            raise RequestError("Use the phone's local address to open Norden.", "403 Forbidden") from None
        return host

    def parse_post(self, environ, host):
        origin = environ.get("HTTP_ORIGIN")
        if (
            (origin and origin != f"{environ.get('wsgi.url_scheme', 'http')}://{host}")
            or environ.get("HTTP_SEC_FETCH_SITE") == "cross-site"
            or not secrets.compare_digest(environ.get("HTTP_X_NORDEN_TOKEN", "").encode(), self.csrf.encode())
        ):
            raise RequestError("Refresh Norden before submitting again.", "403 Forbidden")
        if environ.get("CONTENT_TYPE", "").split(";")[0].lower() != "application/json":
            raise RequestError("Send JSON for changes.", "415 Unsupported Media Type")
        try:
            size = int(environ.get("CONTENT_LENGTH") or 0)
            if not 0 < size <= BODY_LIMIT:
                raise RequestError("The change is too large or empty.", "413 Payload Too Large")
            data = json.loads(environ["wsgi.input"].read(size))
            json.dumps(data, ensure_ascii=False, allow_nan=False).encode("utf-8")
        except (ValueError, UnicodeError, RecursionError):
            raise RequestError("The change could not be read.") from None
        if not isinstance(data, dict) or not isinstance(data.get("action"), str) or not isinstance(data.get("data"), dict):
            raise RequestError("Send an action and its data.")
        return data["action"], data["data"]

    def __call__(self, environ, start_response):
        status = "200 OK"
        headers = []
        try:
            host = self.check_host(environ)
            path = environ["PATH_INFO"]
            method = environ["REQUEST_METHOD"]
            if path.startswith("/api/private/"):
                payload = self.private_request(environ, host, path.removeprefix("/api/private/"), method, headers)
                if isinstance(payload, bytes):
                    start_response("200 OK", headers)
                    return [payload]
            elif path == "/api/health" and method == "GET":
                payload = {"status": "ok"}
            elif path == "/api/calendar.ics" and method == "GET":
                with closing(self.connect()) as db:
                    calendar_id = db.execute("SELECT value FROM settings WHERE key = 'calendar_uid'").fetchone()[0]
                    body = encode_calendar(db.execute("SELECT * FROM household_events ORDER BY day, start_time, id"), calendar_id)
                start_response("200 OK", [
                    ("Content-Type", "text/calendar; charset=utf-8"), ("Content-Length", str(len(body))),
                    ("Content-Disposition", 'attachment; filename="norden-household.ics"'), ("Cache-Control", "no-store"),
                ])
                return [body]
            elif path == "/api/state" and method == "GET":
                with closing(self.connect()) as db, db:
                    db.execute("BEGIN")
                    payload = self.snapshot(db)
            elif path == "/api/history" and method == "GET":
                before = parse_qs(environ.get("QUERY_STRING", "")).get("before", [""])[0]
                if not before.isascii() or not before.isdigit() or len(before) > 16:
                    raise RequestError("Choose a valid history page.")
                with closing(self.connect()) as db:
                    payload = {"history": self.history(db, int(before))}
            elif path == "/api/actions" and method == "POST":
                action, data = self.parse_post(environ, host)
                if action == "device.refresh":
                    self.refresh_network()
                with closing(self.connect()) as db, db:
                    result = {}
                    if action != "device.refresh":
                        db.execute("BEGIN IMMEDIATE")
                        result = self.mutate(db, action, data)
                    payload = {"state": self.snapshot(db), "result": result}
            else:
                raise RequestError("Page not found.", "404 Not Found")
        except RequestError as error:
            status, payload = error.status, {"error": str(error)}
        except Exception:
            traceback.print_exc()
            status, payload = "500 Internal Server Error", {"error": "Norden could not save this change. Try again."}
        body = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode()
        start_response(status, headers + [
            ("Content-Type", "application/json; charset=utf-8"), ("Content-Length", str(len(body))),
            ("Cache-Control", "no-store"), ("X-Content-Type-Options", "nosniff"),
        ])
        return [body]

    def private_request(self, environ, host, path, method, headers):
        secure = environ.get("wsgi.url_scheme") == "https"
        if self.require_https and not secure:
            raise RequestError("Open Norden over HTTPS to use private features.", "403 Forbidden")
        token_hash = accounts.read_session(environ, secure)
        query = parse_qs(environ.get("QUERY_STRING", ""))
        with closing(self.connect()) as db:
            if path == "session" and method == "GET":
                return {**self.accounts.status(db, token_hash), "csrf": self.csrf, "secure": secure}
            if path == "account" and method == "POST":
                action, data = self.parse_post(environ, host)
                payload, session = self.accounts.mutate(db, action, data, token_hash, environ.get("REMOTE_ADDR", "unknown"))
                if session is not None:
                    headers.append(("Set-Cookie", accounts.session_cookie(session, secure)))
                return payload
            if path == "members" and method == "GET":
                accounts.require_user(db, token_hash, owner=True)
                return {"members": self.accounts.members(db)}
            if path in {"finance", "health"} and method == "POST":
                action, data = self.parse_post(environ, host)
                with db:
                    db.execute("BEGIN IMMEDIATE")
                    owner = accounts.require_user(db, token_hash)["id"]
                    (finance if path == "finance" else health).mutate(db, owner, action, data)
                return {"saved": True}
            if method != "GET":
                raise RequestError("Page not found.", "404 Not Found")
            with db:
                db.execute("BEGIN")
                owner = accounts.require_user(db, token_hash)["id"]
                if path == "finance":
                    month = query.get("month", [date.today().strftime("%Y-%m")])[0]
                    return finance.snapshot(db, owner, finance.month_key({"month": month}))
                if path in {"health", "reminders"}:
                    today = query.get("day", [date.today().isoformat()])[0]
                    today = calendar_date({"day": today}, "day").isoformat()
                    if path == "health":
                        dose_day = private_day({"day": query.get("dose_day", [today])[0]})
                        return health.snapshot(db, owner, today, dose_day)
                    return {"items": finance.reminders(db, owner, today)}
                if path == "finance.ics":
                    body = finance.export_calendar(db, owner)
                    headers.extend([
                        ("Content-Type", "text/calendar; charset=utf-8"), ("Content-Length", str(len(body))),
                        ("Content-Disposition", 'attachment; filename="norden-renewals.ics"'), ("Cache-Control", "no-store"),
                    ])
                    return body
            raise RequestError("Page not found.", "404 Not Found")


def main():
    from waitress import serve

    parser = argparse.ArgumentParser(description="Norden household dashboard API")
    parser.add_argument("--db", default="norden.sqlite3")
    parser.add_argument("--lan", default="192.168.0.0/24")
    parser.add_argument("--router", default="192.168.0.1")
    parser.add_argument("--port", type=int, default=8091)
    parser.add_argument("--public-hosts", default=os.environ.get("NORDEN_PUBLIC_HOSTS", ""))
    parser.add_argument("--require-https", action="store_true", default=os.environ.get("NORDEN_REQUIRE_HTTPS") == "1")
    parser.add_argument("--no-lan-monitor", action="store_true", default=os.environ.get("NORDEN_DISABLE_LAN_MONITOR") == "1")
    parser.add_argument("--setup-code", action="store_true", help="Print a one-time owner setup code from this terminal")
    parser.add_argument("--reset-password", metavar="USERNAME", help="Reset an account password locally")
    args = parser.parse_args()
    app = Norden(args.db, args.lan, args.router, args.public_hosts.split(","), args.require_https, not args.no_lan_monitor)
    if args.setup_code:
        try:
            print(accounts.issue_setup_code(app))
        except RequestError as error:
            parser.error(str(error))
        return
    if args.reset_password:
        if not os.isatty(0):
            parser.error("Run the password reset command from an interactive terminal.")
        password = getpass.getpass("New password: ")
        if password != getpass.getpass("Confirm password: "):
            parser.error("The passwords did not match.")
        try:
            accounts.reset_password(app, args.reset_password, password)
        except RequestError as error:
            parser.error(str(error))
        print("Password reset. Existing sessions ended.")
        return
    threading.Thread(target=app.monitor, daemon=True, name="network-status").start()
    serve(app, host="127.0.0.1", port=args.port, threads=4, connection_limit=48, max_request_body_size=BODY_LIMIT,
          trusted_proxy="127.0.0.1", trusted_proxy_headers={"x-forwarded-proto", "x-forwarded-for"},
          channel_timeout=30, cleanup_interval=10, ident="Norden")


if __name__ == "__main__":
    main()
