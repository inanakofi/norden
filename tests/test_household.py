import json
from contextlib import closing
from io import BytesIO
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import server


class HouseholdRoutes(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.app = server.Norden(Path(folder.name) / "norden.sqlite3", "192.168.0.0/24", "192.168.0.1")

    def request(self, path, body=None):
        if isinstance(body, dict):
            body = json.dumps(body).encode()
        result = {}

        def start(status, headers):
            result.update(status=int(status.split()[0]), type=dict(headers)["Content-Type"])

        payload = b"".join(self.app({
            "PATH_INFO": path, "HTTP_HOST": "127.0.0.1:8091", "wsgi.url_scheme": "http",
            "HTTP_X_NORDEN_TOKEN": self.app.csrf, "HTTP_ORIGIN": "http://127.0.0.1:8091",
            "REQUEST_METHOD": "GET" if body is None else "POST", "CONTENT_TYPE": "application/json",
            "CONTENT_LENGTH": str(len(body or b"")), "wsgi.input": BytesIO(body or b""),
        }, start))
        return result["status"], json.loads(payload) if result["type"].startswith("application/json") else payload

    def action(self, action, **data):
        return self.request("/api/actions", {"action": action, "data": data})

    def state(self):
        return self.request("/api/state")[1]

    def test_malformed_input_cannot_change_rows(self):
        cases = [
            b'{"action":"grocery.save","data":{"name":"bad\\ud800","aisle":"Produce"}}',
            b'{"action":"grocery.save","data":{"name":"Cucumber","aisle":"Produce","quantity":NaN}}',
            b"[" * 1500 + b"]" * 1500,
        ]
        for body in cases:
            self.assertEqual(self.request("/api/actions", body)[0], 400)
        self.assertEqual(len(self.state()["groceries"]), 4)

    def test_deleted_items_do_not_pollute_trip_history(self):
        self.action("grocery.save", name="Tomato", aisle="Produce", quantity="1")
        item = next(row for row in self.state()["groceries"] if row["name"] == "Tomato")
        self.assertEqual(self.action("grocery.toggle", id=item["id"], done=True)[0], 200)
        self.assertEqual(self.action("grocery.delete", id=item["id"])[0], 200)
        self.assertEqual(self.action("grocery.save", id=item["id"], name="Tomato", aisle="Produce", quantity="2")[0], 404)
        self.action("grocery.save", name="Plantain", aisle="Produce")
        item = next(row for row in self.state()["groceries"] if row["name"] == "Plantain")
        self.action("grocery.toggle", id=item["id"], done=True)
        self.action("grocery.save", id=item["id"], name="Ripe plantain", aisle="Produce")
        status, result = self.action("grocery.clear", day="2026-11-28")
        self.assertEqual(status, 200)
        self.assertGreater(result["result"]["trip_id"], 0)
        self.assertEqual([row["name"] for row in result["state"]["suggestions"]], ["Ripe plantain"])

    def test_meals_preserve_an_occupied_slot(self):
        before = self.state()["meals"][0]
        recipe = next(row["id"] for row in self.state()["recipes"] if row["id"] != before["recipe_id"])
        self.assertEqual(self.action("meal.save", day=before["day"], slot=before["slot"], recipe_id=recipe)[0], 409)
        self.assertEqual(self.state()["meals"][0], before)
        self.assertEqual(self.action("meal.save", id=before["id"], day=before["day"], slot=before["slot"], recipe_id=recipe)[0], 200)
        self.assertEqual(self.state()["meals"][0]["recipe_id"], recipe)

    def test_chore_and_household_workflows(self):
        self.assertEqual(self.action("chore.save", name="Replace filter", category="Maintenance", due="2026-11-28",
                                     repeat_days=7, assignee="Alex")[0], 200)
        item = next(row for row in self.state()["chores"] if row["name"] == "Replace filter")
        self.action("chore.snooze", id=item["id"], due=item["due"], until="2026-11-30")
        after = next(row for row in self.state()["chores"] if row["id"] == item["id"])
        self.assertEqual(after["snoozed_until"], "2026-11-30")
        self.assertEqual(self.action("chore.skip", id=item["id"], due=item["due"], day="2026-11-30")[0], 200)
        self.assertEqual(self.action("chore.complete", id=item["id"], due=item["due"], day="2026-11-30")[0], 409)
        self.assertEqual(self.state()["history"][0]["outcome"], "skipped")
        self.assertEqual(self.action("event.save", name="Bin day", kind="Bin day", day="2026-11-28",
                                     start_time="", repeat="weekly", reminder=1440)[0], 200)
        content = self.request("/api/calendar.ics")[1]
        self.assertIn(b"RRULE:FREQ=WEEKLY", content)
        self.assertIn(b"TRIGGER:-P1D", content)
        self.assertEqual(self.action("pantry.save", name="Tomato", kind="Opened", use_by="2026-11-30")[0], 200)
        self.assertEqual(self.action("reference.save", name="Filter", kind="Filters & parts", notes="Model 123")[0], 200)
        self.assertEqual(self.state()["reference"][0]["notes"], "Model 123")

    def test_catalog_variants_and_network_toggle(self):
        self.assertEqual(len(self.app.catalog), 120)
        for recipe in self.app.catalog.values():
            server.recipe_values(recipe)
        a = self.action("catalog.save", key="light-beef")[1]
        b = self.action("catalog.save", key="light-beef")[1]
        self.assertEqual(a["result"]["recipe_id"], b["result"]["recipe_id"])
        self.assertGreater(self.action("catalog.shop", key="light-beef")[1]["result"]["added"], 0)
        self.assertEqual(self.action("catalog.shop", key="light-beef")[1]["result"]["added"], 0)
        self.app.monitor_lan = False
        with patch.object(self.app, "probe", side_effect=AssertionError("disabled monitoring contacted the network")):
            self.assertEqual(self.action("device.refresh")[0], 200)
        self.assertEqual(self.action("device.save", address="192.168.0.20", mode="ping", name="Printer", kind="Printer")[0], 403)
        self.assertFalse(self.state()["monitor_lan"])
        with closing(self.app.connect()) as db:
            self.assertEqual(db.execute("PRAGMA integrity_check").fetchone()[0], "ok")
