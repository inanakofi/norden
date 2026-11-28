"""Personal measurements, medication schedules and optional cycle tracking."""

from datetime import date, timedelta
from statistics import median

from private_input import RequestError, clock, day, number, option, record_id, remove, save, selected, text


METRICS = ("Weight", "Blood pressure", "Blood glucose")
CONTEXTS = ("Unspecified", "Fasting", "Before meal", "After meal", "Bedtime")
DOSE_STATUS = ("Taken", "Skipped")
SCHEMA = """
CREATE TABLE IF NOT EXISTS health_settings (
    owner_id INTEGER PRIMARY KEY REFERENCES accounts(id), height_cm REAL
);
CREATE TABLE IF NOT EXISTS measurements (
    id INTEGER PRIMARY KEY, owner_id INTEGER NOT NULL REFERENCES accounts(id),
    metric TEXT NOT NULL, day TEXT NOT NULL, time TEXT NOT NULL, value REAL NOT NULL,
    second_value REAL, unit TEXT NOT NULL, context TEXT NOT NULL, notes TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS measurements_owner_day ON measurements(owner_id,day,time);
CREATE TABLE IF NOT EXISTS medications (
    id INTEGER PRIMARY KEY, owner_id INTEGER NOT NULL REFERENCES accounts(id),
    name TEXT NOT NULL, dose TEXT NOT NULL, times TEXT NOT NULL, refill_day TEXT NOT NULL,
    active INTEGER NOT NULL, notes TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS medications_by_owner ON medications(owner_id,active,name);
CREATE TABLE IF NOT EXISTS medication_doses (
    owner_id INTEGER NOT NULL REFERENCES accounts(id),
    medication_id INTEGER NOT NULL REFERENCES medications(id),
    day TEXT NOT NULL, time TEXT NOT NULL, status TEXT NOT NULL,
    PRIMARY KEY(owner_id,medication_id,day,time)
);
CREATE INDEX IF NOT EXISTS doses_by_owner_day ON medication_doses(owner_id,day,time);
CREATE TABLE IF NOT EXISTS cycles (
    id INTEGER PRIMARY KEY, owner_id INTEGER NOT NULL REFERENCES accounts(id),
    day TEXT NOT NULL, end_day TEXT NOT NULL, symptoms TEXT NOT NULL, UNIQUE(owner_id,day)
);
CREATE TABLE IF NOT EXISTS ovulation_observations (
    id INTEGER PRIMARY KEY, owner_id INTEGER NOT NULL REFERENCES accounts(id),
    day TEXT NOT NULL, kind TEXT NOT NULL, notes TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS ovulation_by_owner_day ON ovulation_observations(owner_id,day);
"""


def cycle_estimates(cycles, today):
    starts = [date.fromisoformat(row["day"]) for row in cycles if row["day"] <= today][-7:]
    lengths = [(right - left).days for left, right in zip(starts, starts[1:])]
    if len(lengths) < 3:
        return {"reason": "Log four period start dates to see estimates."}
    if min(lengths) < 21 or max(lengths) > 35 or max(lengths) - min(lengths) > 7:
        return {"reason": "Cycle length has varied too much for a useful estimate."}
    first = starts[-1] + timedelta(days=min(lengths) - 1)
    last = starts[-1] + timedelta(days=max(lengths) + 1)
    if last.isoformat() < today:
        return {"reason": "The last estimate has passed. Log your next period to refresh it."}
    predicted = starts[-1] + timedelta(days=int(median(lengths)))
    return {
        "period": [first.isoformat(), last.isoformat()], "typical_period_day": predicted.isoformat(),
        "ovulation": [(first - timedelta(days=16)).isoformat(), (last - timedelta(days=12)).isoformat()],
        "cycles_used": len(lengths),
    }


def snapshot(db, owner, today, dose_day=None):
    def rows(sql, *params):
        return [dict(row) for row in db.execute(sql, (owner, *params))]

    settings = db.execute("SELECT height_cm FROM health_settings WHERE owner_id=?", (owner,)).fetchone()
    cycles = rows("SELECT * FROM cycles WHERE owner_id=? ORDER BY day")
    return {
        "height_cm": settings["height_cm"] if settings else None,
        "measurements": rows("SELECT * FROM measurements WHERE owner_id=? ORDER BY day DESC,time DESC,id DESC"),
        "medications": rows("SELECT * FROM medications WHERE owner_id=? ORDER BY active DESC,name"),
        "doses": rows("SELECT * FROM medication_doses WHERE owner_id=? ORDER BY day DESC,time DESC LIMIT 180"),
        "selected_doses": rows("SELECT * FROM medication_doses WHERE owner_id=? AND day=? ORDER BY time", dose_day or today),
        "cycles": cycles,
        "observations": rows("SELECT * FROM ovulation_observations WHERE owner_id=? ORDER BY day DESC,id DESC"),
        "estimates": cycle_estimates(cycles, today),
    }


def mutate(db, owner, action, data):
    if action == "height.save":
        raw = data.get("height_cm")
        height = None if raw == "" else float(number(data, "height_cm", 30, 280))
        db.execute("INSERT OR REPLACE INTO health_settings VALUES (?,?)", (owner, height))
    elif action.startswith("measurement."):
        measurement(db, owner, action, data)
    elif action.startswith("medication.") or action.startswith("dose."):
        medication(db, owner, action, data)
    elif action.startswith("cycle.") or action.startswith("ovulation."):
        cycle(db, owner, action, data)
    else:
        raise RequestError("Unknown health action.", "404 Not Found")


def measurement(db, owner, action, data):
    identity = record_id(data, optional=action == "measurement.save")
    if action == "measurement.delete":
        return remove(db, "measurements", owner, identity)
    if action != "measurement.save":
        raise RequestError("Unknown measurement action.", "404 Not Found")
    metric = option(data, "metric", METRICS)
    unit = option(data, "unit", {
        "Weight": ("kg", "lb"), "Blood pressure": ("mmHg",), "Blood glucose": ("mg/dL", "mmol/L"),
    }[metric])
    secondary = None
    context = ""
    if metric == "Blood pressure":
        value = number(data, "value", 1, 400, 0)
        secondary = int(number(data, "second_value", 1, 400, 0))
        if secondary >= value:
            raise RequestError("Check that the systolic reading is above the diastolic reading.")
    else:
        value = number(data, "value", 0.01, 2000 if unit == "mg/dL" else 1500)
        if metric == "Blood glucose":
            context = option(data, "context", CONTEXTS)
    save(db, "measurements", owner, identity, {
        "metric": metric, "day": day(data), "time": clock(data), "value": float(value), "second_value": secondary,
        "unit": unit, "context": context, "notes": text(data, "notes", 1000, True),
    })


def medication(db, owner, action, data):
    identity = record_id(data, optional=action == "medication.save")
    if action == "medication.save":
        times = sorted({clock({"time": part.strip()}) for part in text(data, "times", 160).split(",")})
        if len(times) > 12:
            raise RequestError("Add up to 12 scheduled times.")
        if type(data.get("active")) is not bool:
            raise RequestError("Choose the medication status.")
        save(db, "medications", owner, identity, {
            "name": text(data, "name"), "dose": text(data, "dose", 140), "times": ", ".join(times),
            "refill_day": day(data, "refill_day", True), "active": int(data["active"]), "notes": text(data, "notes", 1000, True),
        })
        return
    row = selected(db, "medications", owner, identity)
    if action == "medication.delete":
        db.execute("DELETE FROM medication_doses WHERE owner_id=? AND medication_id=?", (owner, identity))
        remove(db, "medications", owner, identity)
        return
    if action not in {"dose.mark", "dose.undo"}:
        raise RequestError("Unknown medication action.", "404 Not Found")
    recorded_day = day(data)
    time = clock(data)
    if action == "dose.undo":
        db.execute("DELETE FROM medication_doses WHERE owner_id=? AND medication_id=? AND day=? AND time=?",
                   (owner, identity, recorded_day, time))
    else:
        if time not in row["times"].split(", "):
            raise RequestError("Choose a scheduled dose.")
        status = option(data, "status", DOSE_STATUS)
        db.execute("INSERT OR REPLACE INTO medication_doses VALUES (?,?,?,?,?)", (owner, identity, recorded_day, time, status))


def cycle(db, owner, action, data):
    if action not in {"cycle.save", "cycle.delete", "ovulation.save", "ovulation.delete"}:
        raise RequestError("Unknown cycle action.", "404 Not Found")
    identity = record_id(data, optional=action.endswith(".save"))
    table = "cycles" if action.startswith("cycle.") else "ovulation_observations"
    if action.endswith(".delete"):
        return remove(db, table, owner, identity)
    start = day(data)
    if table == "ovulation_observations":
        save(db, table, owner, identity, {
            "day": start, "kind": option(data, "kind", ("Ovulation test", "Temperature", "Other observation")),
            "notes": text(data, "notes", 1000),
        })
        return
    end = day(data, "end_day", True)
    if end and end < start:
        raise RequestError("The end date must be on or after the start date.")
    existing = db.execute("SELECT id FROM cycles WHERE owner_id=? AND day=?", (owner, start)).fetchone()
    if existing and existing["id"] != identity:
        raise RequestError("A period with that start date already exists.", "409 Conflict")
    save(db, table, owner, identity, {"day": start, "end_day": end, "symptoms": text(data, "symptoms", 1000, True)})
