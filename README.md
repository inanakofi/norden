<p align="center"><img src="public/norden-icon.svg" width="64" height="64" alt=""></p>

<h1 align="center">Norden</h1>

<p align="center"><strong>A self-hosted dashboard for everyday life at home.</strong></p>

<p align="center">
  <a href="#features">Features</a> ·
  <a href="#quick-start">Quick start</a> ·
  <a href="docs/deployment.md">Deployment</a> ·
  <a href="docs/remote-access.md">Remote access</a> ·
  <a href="SECURITY.md">Security</a>
</p>

Norden gives a household one place to plan meals, shop, and keep track of chores and appointments. It runs on an Android phone with Termux or on a Linux server. The shared tools open directly in a browser. Members can sign in to keep their finances and health records private from other household accounts.

<p align="center"><img src="docs/dashboard.webp" width="1000" alt="Norden’s Home overview with this week’s meal plan, shared groceries, and due chores"></p>

## Features

| Shared household tools | What you can do |
| --- | --- |
| **Today and calendar** | See dinner, meal prep, due chores, and events. Export household events and their reminders to a personal calendar as an `.ics` file. |
| **Groceries and shopping** | Share a list, check off items by aisle, undo a check-off, and get suggestions from completed trips. |
| **Meals and recipes** | Plan meals for the week, schedule prep, and send ingredients to the grocery list. Browse 100 Ghanaian and 20 international recipes, including several versions of jollof and light soup. |
| **Chores and maintenance** | Assign chores, snooze a due date, or skip one occurrence of a repeating chore. Review completion and skip history. |
| **Use it first** | Track leftovers, opened ingredients, and freezer items. Find recipes that use what you already have. |
| **Home reference and network** | Look up bin schedules, appliance details, and maintenance notes. Check local device reachability by ping or TCP when network monitoring is enabled. |

| Private tools | What you can do |
| --- | --- |
| **Finance** | Set monthly limits by category, log expenses, link a receipt to a shopping trip, and record actual bill payments. Track subscription prices and renewals, compare monthly equivalents, and export renewal reminders. |
| **Health** | Chart weight, blood pressure, blood glucose, and BMI. Track prescribed medication schedules, doses, and refills. Log periods and ovulation observations, view estimated cycle windows, and browse sourced exercise and health guides. Cycle estimates are for journaling. |

## Quick start

Try Norden locally with **Python 3.9 or newer** and **Node.js 20.19+ on the 20.x line, or 22.12 and newer**. Check out the repository, then run these commands from its root.

```sh
npm ci
python -m pip install -r requirements.txt
```

Run `python server.py` in one terminal and `npm run dev` in another. Open the local URL Vite prints, usually `http://127.0.0.1:5173`. Vite forwards API requests to Python on port `8091`. The first run creates `norden.sqlite3` and seeds a few sample household records.

## Documentation

| Guide | What it covers |
| --- | --- |
| [Deployment](docs/deployment.md) | Termux and Nginx from scratch, Linux VM and VPS setup, HTTPS, backups, and updates. |
| [Owner setup code](docs/deployment.md#generate-the-owner-setup-code) | Generate the first code on the server, create the owner account, and invite members. |
| [Security advisory](SECURITY.md) | Local HTTP and HTTPS, remote access, account privacy, and handling sensitive records. |
| [Tailscale and Twingate](docs/remote-access.md) | Private access away from home, for a phone or Linux host. |
| [License](LICENSE) | MIT license for Norden. |

## Privacy and accounts

| Role | Access |
| --- | --- |
| **Guest** | Shared household tools, including edits to shared data. |
| **Member** | Shared tools and their own finance and health records. |
| **Owner** | Member access plus invitations and account management. |

Use the host terminal to [generate the owner setup code](docs/deployment.md#generate-the-owner-setup-code). Records are stored on your server. See the [security advisory](SECURITY.md) before giving anyone outside your home network access.

## Development and configuration

Norden uses React and Vite in the browser, with a Python and Waitress API backed by SQLite. The [recipe catalog source](recipe_data.py) contains the home-kitchen adaptations and source references. Run `npm run catalog` after changing it.

| Setting | Purpose |
| --- | --- |
| `NORDEN_SERVER_NAME` | Override the detected host name. In Termux, you can also put the name in `~/norden/server-name`. Remove the override to restore detection. |
| `NORDEN_LAN` and `NORDEN_ROUTER` | Set the phone’s monitored subnet and router at deploy time. A regular Python installation can use `--lan` and `--router`. |
| `NORDEN_PUBLIC_HOSTS` | Allow one or more comma-separated hostnames when using a reverse proxy. |
| `NORDEN_REQUIRE_HTTPS=1` | Require HTTPS for private routes. |
| `NORDEN_DISABLE_LAN_MONITOR=1` | Disable local device monitoring. Suitable for VPS deployments. |

On Termux, the startup script reads runtime environment settings from `~/norden/server.env`. Apply changes by restarting the API or redeploying.

Run the automated tests and a production build from the repository root.

```sh
python -m unittest discover -s tests -v
npm run build
```

The dashboard screenshot uses sample records. The kitchen illustration was generated with ImageGen and is included as [a WebP asset](public/norden-kitchen.webp).
