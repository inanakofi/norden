"""Private budgets, purchases, bills and subscription renewals."""

import re
from calendar import monthrange
from datetime import date, datetime, timedelta, timezone

from calendar_export import encode_calendar
from private_input import RequestError, day, number, option, record_id, remove, save, selected, text


CATEGORIES = ("Groceries", "Utilities", "Transport", "Housing", "Subscriptions", "Dining", "Health", "Other")
INTERVALS = (1, 3, 6, 12)

SCHEMA = """
CREATE TABLE IF NOT EXISTS shopping_trips (
    id INTEGER PRIMARY KEY, day TEXT NOT NULL, item_count INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS finance_settings (
    owner_id INTEGER PRIMARY KEY REFERENCES accounts(id), currency TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS budgets (
    owner_id INTEGER NOT NULL REFERENCES accounts(id), month TEXT NOT NULL, category TEXT NOT NULL, cents INTEGER NOT NULL,
    PRIMARY KEY(owner_id,month,category)
);
CREATE TABLE IF NOT EXISTS bills (
    id INTEGER PRIMARY KEY, owner_id INTEGER NOT NULL REFERENCES accounts(id), name TEXT NOT NULL,
    category TEXT NOT NULL, day TEXT NOT NULL, expected_cents INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS bills_by_owner_day ON bills(owner_id,day);
CREATE TABLE IF NOT EXISTS expenses (
    id INTEGER PRIMARY KEY, owner_id INTEGER NOT NULL REFERENCES accounts(id), name TEXT NOT NULL,
    category TEXT NOT NULL, day TEXT NOT NULL, cents INTEGER NOT NULL, notes TEXT NOT NULL DEFAULT '',
    trip_id INTEGER REFERENCES shopping_trips(id), bill_id INTEGER REFERENCES bills(id),
    UNIQUE(owner_id,trip_id), UNIQUE(owner_id,bill_id)
);
CREATE INDEX IF NOT EXISTS expenses_by_owner_day ON expenses(owner_id,day);
CREATE TABLE IF NOT EXISTS subscriptions (
    id INTEGER PRIMARY KEY, owner_id INTEGER NOT NULL REFERENCES accounts(id), name TEXT NOT NULL,
    cents INTEGER NOT NULL, months INTEGER NOT NULL, day TEXT NOT NULL, reminder_days INTEGER NOT NULL,
    active INTEGER NOT NULL, notes TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS subscriptions_by_owner_day ON subscriptions(owner_id,active,day);
CREATE TABLE IF NOT EXISTS subscription_prices (
    id INTEGER PRIMARY KEY, owner_id INTEGER NOT NULL REFERENCES accounts(id),
    subscription_id INTEGER NOT NULL REFERENCES subscriptions(id) ON DELETE CASCADE,
    day TEXT NOT NULL, cents INTEGER NOT NULL, months INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS subscription_prices_by_owner ON subscription_prices(owner_id,day);
"""


def month_key(data):
    month = text(data, "month", 7)
    if not re.fullmatch(r"(?:19|20|21)[0-9]{2}-(?:0[1-9]|1[0-2])", month):
        raise RequestError("Choose a valid month.")
    return month


def money(data, key="amount"):
    return int(number(data, key, 0, 999_999_999) * 100)


def snapshot(db, owner, month):
    def rows(sql, *params):
        return [dict(row) for row in db.execute(sql, (owner, *params))]

    currency = db.execute("SELECT currency FROM finance_settings WHERE owner_id=?", (owner,)).fetchone()
    year, month_number = map(int, month.split("-"))
    first = date(year, month_number, 1)
    last = first.replace(day=monthrange(year, month_number)[1])
    return {
        "currency": currency["currency"] if currency else None,
        "month": month,
        "categories": CATEGORIES,
        "budgets": rows("SELECT category,cents FROM budgets WHERE owner_id=? AND month=? ORDER BY category", month),
        "expenses": rows("SELECT * FROM expenses WHERE owner_id=? AND day BETWEEN ? AND ? ORDER BY day DESC,id DESC",
                         first.isoformat(), last.isoformat()),
        "bills": rows(
            "SELECT b.*,e.cents AS paid_cents,e.day AS paid_day FROM bills b LEFT JOIN expenses e "
            "ON e.owner_id=b.owner_id AND e.bill_id=b.id WHERE b.owner_id=? ORDER BY e.id IS NOT NULL,b.day,b.id",
        ),
        "subscriptions": rows("SELECT * FROM subscriptions WHERE owner_id=? ORDER BY active DESC,day,id"),
        "prices": rows("SELECT * FROM subscription_prices WHERE owner_id=? ORDER BY day DESC,id DESC"),
        "trips": rows(
            "SELECT t.*,e.id AS expense_id FROM shopping_trips t LEFT JOIN expenses e "
            "ON e.owner_id=? AND e.trip_id=t.id ORDER BY t.day DESC,t.id DESC LIMIT 100",
        ),
    }


def mutate(db, owner, action, data):
    if action == "currency.save":
        currency = text(data, "currency", 3).upper()
        if not re.fullmatch("[A-Z]{3}", currency):
            raise RequestError("Enter a three-letter currency code.")
        stored = db.execute("SELECT currency FROM finance_settings WHERE owner_id=?", (owner,)).fetchone()
        if stored and stored["currency"] != currency and any(
            db.execute(f"SELECT 1 FROM {table} WHERE owner_id=? LIMIT 1", (owner,)).fetchone()
            for table in ("expenses", "bills", "subscriptions", "budgets")
        ):
            raise RequestError("Currency can only be changed before adding financial records.")
        db.execute("INSERT OR REPLACE INTO finance_settings VALUES (?,?)", (owner, currency))
        return
    if not db.execute("SELECT 1 FROM finance_settings WHERE owner_id=?", (owner,)).fetchone():
        raise RequestError("Set your currency first.")
    if action in {"budget.save", "budget.delete"}:
        month = month_key(data)
        category = option(data, "category", CATEGORIES)
        if action == "budget.delete":
            db.execute("DELETE FROM budgets WHERE owner_id=? AND month=? AND category=?", (owner, month, category))
        else:
            db.execute("INSERT OR REPLACE INTO budgets VALUES (?,?,?,?)", (owner, month, category, money(data)))
        return
    if action.startswith("expense."):
        return expense(db, owner, action, data)
    if action.startswith("bill."):
        return bill(db, owner, action, data)
    if action.startswith("subscription."):
        return subscription(db, owner, action, data)
    raise RequestError("Unknown finance action.", "404 Not Found")


def expense(db, owner, action, data):
    identity = record_id(data, optional=action == "expense.save")
    previous = selected(db, "expenses", owner, identity) if identity is not None else None
    if previous and previous["bill_id"]:
        raise RequestError("Manage this payment from Bills.")
    if action == "expense.delete":
        remove(db, "expenses", owner, identity)
    elif action == "expense.save":
        trip = record_id(data, "trip_id", optional=True)
        if trip is not None:
            if not db.execute("SELECT 1 FROM shopping_trips WHERE id=?", (trip,)).fetchone():
                raise RequestError("Shopping trip not found.", "404 Not Found")
            existing = db.execute("SELECT id FROM expenses WHERE owner_id=? AND trip_id=?", (owner, trip)).fetchone()
            if existing and existing["id"] != identity:
                raise RequestError("You already logged a receipt for that trip.", "409 Conflict")
        save(db, "expenses", owner, identity, {
            "name": text(data, "name"), "category": option(data, "category", CATEGORIES),
            "day": day(data), "cents": money(data), "notes": text(data, "notes", 1000, True), "trip_id": trip,
        })
    else:
        raise RequestError("Unknown expense action.", "404 Not Found")


def bill(db, owner, action, data):
    identity = record_id(data, optional=action == "bill.save")
    if action == "bill.save":
        name, category = text(data, "name"), option(data, "category", CATEGORIES)
        save(db, "bills", owner, identity, {"name": name, "category": category, "day": day(data), "expected_cents": money(data)})
        if identity is not None:
            db.execute("UPDATE expenses SET name=?,category=? WHERE owner_id=? AND bill_id=?", (name, category, owner, identity))
        return
    row = selected(db, "bills", owner, identity)
    if action == "bill.pay":
        paid_day, paid_cents = day(data), money(data)
        if paid_cents <= 0:
            raise RequestError("Enter the amount actually paid.")
        db.execute(
            "INSERT INTO expenses(owner_id,name,category,day,cents,bill_id) VALUES (?,?,?,?,?,?) "
            "ON CONFLICT(owner_id,bill_id) DO UPDATE SET cents=excluded.cents,day=excluded.day",
            (owner, row["name"], row["category"], paid_day, paid_cents, identity),
        )
    elif action == "bill.unpay":
        db.execute("DELETE FROM expenses WHERE owner_id=? AND bill_id=?", (owner, identity))
    elif action == "bill.delete":
        if db.execute("SELECT 1 FROM expenses WHERE owner_id=? AND bill_id=?", (owner, identity)).fetchone():
            raise RequestError("Undo the payment before deleting the bill.")
        remove(db, "bills", owner, identity)
    else:
        raise RequestError("Unknown bill action.", "404 Not Found")


def subscription(db, owner, action, data):
    identity = record_id(data, optional=action == "subscription.save")
    if action == "subscription.delete":
        return remove(db, "subscriptions", owner, identity)
    if action == "subscription.advance":
        row = selected(db, "subscriptions", owner, identity)
        if not row["active"] or row["day"] != day(data, "expected_day"):
            raise RequestError("The renewal date has changed. Refresh and try again.", "409 Conflict")
        current = date.fromisoformat(row["day"])
        year, month = divmod(current.year * 12 + current.month - 1 + row["months"], 12)
        month += 1
        last_day = monthrange(year, month)[1]
        anchor = row["anchor_day"] if row["anchor_day"] is not None else billing_anchor(current)
        target_day = min(anchor or last_day, last_day)
        following = date(year, month, target_day).isoformat()
        month_key({"month": following[:7]})
        db.execute("UPDATE subscriptions SET day=?,anchor_day=? WHERE owner_id=? AND id=?", (following, anchor, owner, identity))
        return
    if action != "subscription.save":
        raise RequestError("Unknown subscription action.", "404 Not Found")
    previous = selected(db, "subscriptions", owner, identity) if identity else None
    cents = money(data)
    months = int(number(data, "months", 1, 12, 0))
    option({"months": months}, "months", INTERVALS)
    if type(data.get("active")) is not bool:
        raise RequestError("Choose the subscription status.")
    next_day = day(data)
    anchor = previous["anchor_day"] if previous and previous["day"] == next_day else billing_anchor(date.fromisoformat(next_day))
    identity = save(db, "subscriptions", owner, identity, {
        "name": text(data, "name"), "cents": cents, "months": months, "day": next_day, "anchor_day": anchor,
        "reminder_days": int(number(data, "reminder_days", 0, 30, 0)),
        "active": int(data["active"]), "notes": text(data, "notes", 1000, True),
    })
    if not previous or (previous["cents"], previous["months"]) != (cents, months):
        db.execute("INSERT INTO subscription_prices(owner_id,subscription_id,day,cents,months) VALUES (?,?,?,?,?)",
                   (owner, identity, day(data, "price_day"), cents, months))


def billing_anchor(day):
    # Zero represents an end-of-month schedule. Keep the original day when a short month clamps it.
    return 0 if day.day == monthrange(day.year, day.month)[1] else day.day


def reminders(db, owner, today):
    through = (date.fromisoformat(today) + timedelta(days=30)).isoformat()
    bills = db.execute(
        "SELECT name,day FROM bills b WHERE owner_id=? AND day<=? AND NOT EXISTS "
        "(SELECT 1 FROM expenses e WHERE e.owner_id=b.owner_id AND e.bill_id=b.id) ORDER BY day LIMIT 20", (owner, through),
    )
    event_list = [{"name": r["name"], "day": r["day"], "detail": "Bill due"} for r in bills]
    for r in db.execute("SELECT name,day,reminder_days FROM subscriptions WHERE owner_id=? AND active=1 ORDER BY day", (owner,)):
        if (date.fromisoformat(r["day"]) - timedelta(days=r["reminder_days"])).isoformat() <= today:
            event_list.append({"name": r["name"], "day": r["day"], "detail": "Subscription renews"})
    return sorted(event_list, key=lambda row: row["day"])[:20]


def export_calendar(db, owner):
    calendar_id = db.execute("SELECT value FROM settings WHERE key='calendar_uid'").fetchone()[0]
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    events = [
        {"id": f"subscription-{row['id']}", "name": row["name"], "kind": "Subscription renewal",
         "day": row["day"], "start_time": "", "repeat": "none", "notes": "",
         "reminder": row["reminder_days"] * 1440, "remind_on_day": True, "updated_at": now}
        for row in db.execute("SELECT * FROM subscriptions WHERE owner_id=? AND active=1 ORDER BY day,id", (owner,))
    ]
    return encode_calendar(events, f"{calendar_id}-finance-{owner}", "Norden finance")
