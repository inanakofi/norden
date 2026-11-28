# Norden

Norden is a shared household dashboard. SQLite on the server stores groceries, saved recipes, meal prep, assigned chores, household events, food to use up, home reference notes, and network devices. Anyone who can reach the dashboard on the household network can edit it.

## Development

Install the frontend dependencies with `npm ci` and Python dependencies with `python -m pip install -r requirements.txt`. Run `python server.py` and `npm run dev` in separate terminals. The dev server forwards `/api` requests to the Python process. Use `npm run catalog` after editing the original home-kitchen adaptations and reference links in `recipe_data.py`.

## Phone deployment

Build the frontend with `npm run build`. Transfer `dist/`, `server.py`, `calendar_export.py`, `deploy.sh`, and the Waitress 3.0.2 wheel to a fresh directory under `~/norden/releases/` on Termux. Run `bash deploy.sh` from that release. The deploy script checks the wheel, backs up the existing database, starts the loopback API, reloads Nginx, and registers the API with Termux:Boot.

The app is served on port 8080. Persistent data is in `~/norden/data/norden.sqlite3`. The sample grocery entries, recipes, meal, and chores are added only when a new database is initialized. Browsing the catalog leaves saved recipes untouched until a recipe is saved or planned. Network checks target the configured local IPv4 subnet and the phone's built-in services. Set `NORDEN_LAN` and `NORDEN_ROUTER` at deployment if the phone moves to another network.

Calendar dates and event times stay local. The `.ics` download includes household events, repeat rules, and reminders for import into a personal calendar. Import an updated copy when the household schedule changes.

## Server display name

At startup, Norden uses the Android marketing name when available, otherwise it uses the Android manufacturer and model or the hostname of a non-Android server. If the detected name is missing or generic, Norden displays **Norden server**.

On Termux, write a custom name to `~/norden/server-name`, for example `printf '%s\n' 'Household Hub' > ~/norden/server-name`, then redeploy or restart the Norden service. Remove the file or leave it empty to restore automatic detection. For a regular Python installation, set `NORDEN_SERVER_NAME` in the service environment and restart it.

## Design asset

`public/norden-kitchen.webp` was generated with the built-in ImageGen tool and encoded as WebP for deployment.

> Create a single realistic editorial architecture photograph for a premium Nordic household dashboard cover, wide horizontal landscape 3:2. A serene Scandinavian kitchen, dark muted evergreen built-in cabinetry on the left in shadow, beautiful daylight from a tall window on the right, honey oak countertops and a pale limestone kitchen island with two green pears and simple ceramic bowls, one leafy olive branch, refined minimalism and physical texture, photographed on a real architectural editorial shoot. Composition has deepest dark pine-green shadows on the left third, main photograph interest centered towards the right, calm natural shadows and highlights. No people, no text, no logos, no graphic elements, no collage, no UI. Sophisticated color grading, restrained and quiet, not stock-smiling generic.
