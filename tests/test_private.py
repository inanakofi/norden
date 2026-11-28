from contextlib import closing
from http.cookies import SimpleCookie
from io import BytesIO
import json
import tempfile
import unittest
from pathlib import Path

import accounts
import server


class PrivateRoutes(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.app = server.Norden(Path(self.temp.name) / "norden.sqlite3", "192.168.0.0/24", "192.168.0.1",
                                 public_hosts=["norden.example.test"])

    def request(self, path, *, cookie="", action=None, data=None, scheme="http", origin=None):
        path, _, query = path.partition("?")
        body = json.dumps({"action": action, "data": data or {}}).encode()
        host = "norden.example.test" if scheme == "https" else "192.168.0.8:8080"
        environ = {
            "HTTP_HOST": host, "HTTP_COOKIE": cookie, "HTTP_ORIGIN": origin or f"{scheme}://{host}", "wsgi.url_scheme": scheme,
            "PATH_INFO": path, "QUERY_STRING": query, "REQUEST_METHOD": "POST" if action else "GET", "CONTENT_TYPE": "application/json",
            "CONTENT_LENGTH": str(len(body)), "wsgi.input": BytesIO(body), "HTTP_X_NORDEN_TOKEN": self.app.csrf,
            "REMOTE_ADDR": "192.168.0.9",
        }
        response = {}

        def start(status, headers):
            response["status"] = int(status.split()[0])
            response["headers"] = dict(headers)

        content = b"".join(self.app(environ, start))
        if response["headers"]["Content-Type"].startswith("application/json"):
            content = json.loads(content)
        return response["status"], content, response["headers"]

    def account(self, action, data, cookie="", scheme="http"):
        return self.request("/api/private/account", action=action, data=data, cookie=cookie, scheme=scheme)

    def private(self, section, cookie="", action=None, data=None):
        return self.request("/api/private/" + section, cookie=cookie, action=action, data=data)

    def setup_owner(self, scheme="http"):
        return self.account("setup", {"code": accounts.issue_setup_code(self.app), "username": "owner",
                                      "password": "an owner test password", "display_name": "Owner"}, scheme=scheme)

    @staticmethod
    def cookie(headers):
        cookie = SimpleCookie(headers["Set-Cookie"])
        name = next(iter(cookie))
        return name + "=" + cookie[name].value

    def joined_members(self):
        status, _, headers = self.setup_owner()
        self.assertEqual(status, 200)
        owner = self.cookie(headers)
        status, invitation, _ = self.account("invite", {"username": "member", "display_name": "Member"}, owner)
        self.assertEqual(status, 200)
        signup = {"username": "member", "code": invitation["invitation"], "password": "a member test password"}
        status, member, headers = self.account("accept", signup)
        self.assertEqual(status, 200)
        self.assertEqual(self.account("accept", signup)[0], 403)
        return owner, self.cookie(headers), member["user"]["id"]

    def test_setup_protection_and_cookie_modes(self):
        self.assertIsNone(self.private("session")[1]["user"])
        self.assertEqual(self.account("setup", {"username": "owner", "code": "x" * 43})[0], 403)
        status, _, headers = self.setup_owner("https")
        self.assertEqual(status, 200)
        self.assertIn("__Host-norden_session=", headers["Set-Cookie"])
        self.assertIn("Secure", headers["Set-Cookie"])
        self.assertEqual(self.private("finance", self.cookie(headers))[0], 401)
        self.assertEqual(self.account("setup", {"username": "owner", "code": "x" * 43})[0], 403)
        self.app.require_https = True
        self.assertEqual(self.private("session")[0], 403)
        self.assertEqual(self.request("/api/state")[0], 200)
        self.assertEqual(self.request("/api/private/health", cookie=self.cookie(headers), scheme="https")[0], 200)
        self.assertEqual(self.request("/api/private/account", action="logout", cookie=self.cookie(headers),
                                      scheme="https", origin="https://another.example.test")[0], 403)

    def test_record_isolation_and_session_revocation(self):
        owner, member, member_id = self.joined_members()
        self.assertEqual(self.private("members", member)[0], 403)
        self.assertEqual(self.account("disable", {"id": member_id}, member)[0], 403)
        for cookie in (owner, member):
            self.assertEqual(self.private("finance", cookie, "currency.save", {"currency": "GHS"})[0], 200)
        self.assertEqual(self.private("finance", member, "expense.save", {
            "name": "Personal expense", "amount": "10.50", "day": "2026-11-30", "category": "Other",
        })[0], 200)
        expense = self.private("finance?month=2026-11", member)[1]["expenses"][0]
        self.assertEqual(self.private("finance?month=2026-11", owner)[1]["expenses"], [])
        self.assertEqual(self.private("finance", owner, "expense.delete", {"id": expense["id"]})[0], 404)
        self.assertEqual(self.private("finance", owner, "expense.save", {"id": expense["id"], "name": "Can't update"})[0], 404)
        self.assertEqual(self.private("health", member, "measurement.save", {
            "metric": "Weight", "day": "2026-11-30", "time": "09:30", "value": "81.20", "unit": "kg", "notes": "Personal note",
        })[0], 200)
        measurement = self.private("health", member)[1]["measurements"][0]
        self.assertEqual(self.private("health", owner)[1]["measurements"], [])
        self.assertEqual(self.private("health", owner, "measurement.delete", {"id": measurement["id"]})[0], 404)
        self.assertEqual(self.private("health")[0], 401)
        self.assertEqual(self.private("finance.ics")[0], 401)
        self.assertNotIn("Personal", json.dumps(self.request("/api/state")[1]))
        self.assertEqual(self.account("disable", {"id": member_id}, owner)[0], 200)
        self.assertEqual(self.private("health", member)[0], 401)
        self.assertEqual(self.account("enable", {"id": member_id}, owner)[0], 200)
        self.assertEqual(self.private("health", member)[0], 401)

    def test_bill_trip_and_private_subscription_reminders(self):
        owner, member, _ = self.joined_members()
        for cookie in (owner, member):
            self.assertEqual(self.private("finance", cookie, "currency.save", {"currency": "GHS"})[0], 200)
        status, body, _ = self.request("/api/actions", action="grocery.clear", data={"day": "2026-11-30"})
        self.assertEqual(status, 200)
        trip = body["result"]["trip_id"]
        receipt = {"trip_id": trip, "day": "2026-11-30", "amount": "20", "category": "Groceries", "name": "Market"}
        self.assertEqual(self.private("finance", owner, "expense.save", receipt)[0], 200)
        self.assertEqual(self.private("finance", owner, "expense.save", receipt)[0], 409)
        self.assertIsNone(self.private("finance?month=2026-11", member)[1]["trips"][0]["expense_id"])
        self.assertEqual(self.private("finance", owner, "budget.save", {
            "month": "2026-11", "category": "Groceries", "amount": "100",
        })[0], 200)
        self.assertEqual(self.private("finance", owner, "bill.save", {
            "name": "Water", "category": "Utilities", "day": "2026-11-30", "amount": "49.99",
        })[0], 200)
        bill = self.private("finance?month=2026-11", owner)[1]["bills"][0]
        for amount in ("50.00", "51.23"):
            self.assertEqual(self.private("finance", owner, "bill.pay", {
                "id": bill["id"], "day": "2026-11-30", "amount": amount,
            })[0], 200)
        expenses = self.private("finance?month=2026-11", owner)[1]["expenses"]
        self.assertEqual([row["cents"] for row in expenses if row["bill_id"]], [5123])
        subscription = {"name": "Private renewal", "amount": "120", "months": 12, "day": "2026-12-02",
                        "reminder_days": 7, "active": True, "price_day": "2026-11-29"}
        self.assertEqual(self.private("finance", member, "subscription.save", subscription)[0], 200)
        sub = self.private("finance", member)[1]["subscriptions"][0]
        self.assertEqual(self.private("finance", member, "subscription.save", dict(subscription, id=sub["id"], amount="130"))[0], 200)
        self.assertEqual(len(self.private("finance", member)[1]["prices"]), 2)
        self.assertIn(b"TRIGGER:-P7D", self.private("finance.ics", member)[1])
        self.assertIn(b"Private renewal", self.private("finance.ics", member)[1])
        self.assertNotIn(b"Private renewal", self.private("finance.ics", owner)[1])
        self.assertNotIn(b"Private renewal", self.request("/api/calendar.ics")[1])
        self.assertIn("Private renewal", str(self.private("reminders?day=2026-11-30", member)[1]))
        self.assertNotIn("Private renewal", str(self.private("reminders?day=2026-11-30", owner)[1]))

    def test_health_journal_and_estimates(self):
        _, member, _ = self.joined_members()
        for day in ("2026-09-01", "2026-09-29", "2026-10-27", "2026-11-24"):
            self.assertEqual(self.private("health", member, "cycle.save", {"day": day})[0], 200)
        state = self.private("health?day=2026-11-28", member)[1]
        self.assertEqual(state["estimates"]["period"], ["2026-12-21", "2026-12-23"])
        self.assertEqual(state["estimates"]["ovulation"], ["2026-12-05", "2026-12-11"])
        self.assertEqual(self.private("health", member, "medication.save", {
            "name": "Medication", "dose": "As prescribed", "times": "08:00, 20:00", "active": True,
        })[0], 200)
        med = self.private("health", member)[1]["medications"][0]
        self.assertEqual(self.private("health", member, "dose.mark", {
            "id": med["id"], "day": "2026-11-28", "time": "08:00", "status": "Taken",
        })[0], 200)
        self.assertEqual(self.private("health", member)[1]["doses"][0]["status"], "Taken")
        with closing(self.app.connect()) as db:
            self.assertEqual(db.execute("PRAGMA foreign_key_check").fetchall(), [])

    def test_monthly_renewal_preserves_billing_day_after_february(self):
        _, _, headers = self.setup_owner()
        owner = self.cookie(headers)
        self.assertEqual(self.private("finance", owner, "currency.save", {"currency": "GHS"})[0], 200)
        subscription = {"name": "Internet", "amount": "100", "months": 1, "day": "2027-01-30",
                        "reminder_days": 7, "active": True, "price_day": "2027-01-30"}
        self.assertEqual(self.private("finance", owner, "subscription.save", subscription)[0], 200)
        row = self.private("finance", owner)[1]["subscriptions"][0]
        for before, after in (("2027-01-30", "2027-02-28"), ("2027-02-28", "2027-03-30")):
            change = {"id": row["id"], "expected_day": before}
            self.assertEqual(self.private("finance", owner, "subscription.advance", change)[0], 200)
            self.assertEqual(self.private("finance", owner, "subscription.advance", change)[0], 409)
            self.assertEqual(self.private("finance", owner)[1]["subscriptions"][0]["day"], after)


if __name__ == "__main__":
    unittest.main()
