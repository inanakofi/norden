# Norden

Norden is a shared household dashboard. SQLite on the server stores groceries, saved recipes, meal prep, assigned chores, household events, food to use up, home reference notes, and network devices. Anyone who can reach the dashboard on the household network can edit it.

## Development

Install the frontend dependencies with `npm ci` and Python dependencies with `python -m pip install -r requirements.txt`. Run `python server.py` and `npm run dev` in separate terminals. The dev server forwards `/api` requests to the Python process. Use `npm run catalog` after editing the original home-kitchen adaptations and reference links in `recipe_data.py`.

Run `python -m unittest discover -s tests -v` to test account setup, record isolation, session revocation, and the private workflows.

## Phone deployment

Build the frontend with `npm ci && npm run build` on a computer. On Termux, install Nginx and Python with `pkg install nginx python python-pip`. Transfer `dist/`, the top-level `*.py` files, `deploy.sh`, and the Waitress 3.0.2 wheel to a fresh release directory under `~/norden/releases/`. Get the wheel with `python -m pip download --only-binary=:all: --no-deps waitress==3.0.2`. Run `bash deploy.sh` from that release for a first install or update. The script verifies the wheel, backs up an existing database, starts the loopback API, and configures Nginx. It also writes a boot script for users who have Termux:Boot installed.

The app is served on port 8080. Persistent data is in `~/norden/data/norden.sqlite3`. The sample grocery entries, recipes, meal, and chores are added only when a new database is initialized. Browsing the catalog leaves saved recipes untouched until a recipe is saved or planned. Network checks target the configured local IPv4 subnet and the phone's built-in services. Set `NORDEN_LAN` and `NORDEN_ROUTER` at deployment if the phone moves to another network.

Calendar dates and event times stay local. The `.ics` download includes household events, repeat rules, and reminders for import into a personal calendar. Import an updated copy when the household schedule changes.

## Account setup and private tools

The shared household pages work without an account. Finance and Health use local accounts. To create the first owner, generate a one-time code in the server terminal and enter it in the **Account** page. The code expires in 30 minutes. Running the command again replaces an unused code.

```sh
# Termux deployment
cd "$HOME/norden/current"
PYTHONPATH="$PWD/vendor" python server.py --db "$HOME/norden/data/norden.sqlite3" --setup-code

# Regular Python installation, from the project directory
python server.py --db /path/to/norden.sqlite3 --setup-code
```

The owner can create a member invitation in **Account** and share the username and one-time code privately. The member chooses **I have an invitation** on the sign-in screen, enters the code within 24 hours, and chooses a password. The owner manages accounts. Finance and Health queries are always scoped to the signed-in user, including exports and reminders. An operator with access to the host or its database and backups can access the underlying data. Protect the database and backups with host filesystem permissions. Run the same terminal command with `--reset-password USERNAME` in place of `--setup-code` to reset a password and end that account’s sessions.

- **Finance** has one currency per account, monthly category limits, expenses, bill payments linked to the expense log, subscription price history, and private upcoming renewal reminders. After finishing a shopping trip, select **Log receipt total** to link a personal expense to that shared trip. To receive reminder alerts with Norden closed, import the private renewal export into a personal calendar that supports alarms.
- **Health** has weight, blood pressure, glucose, and BMI trends, medication schedules and dose history, plus optional period and ovulation tracking. Cycle estimates are approximate and intended for journaling. General tips link to their source guidance.

HTTP supports all features on a trusted home network. Passwords, sessions, and records are unencrypted in transit over HTTP. Use HTTPS for remote access or when the home network is shared with devices you don't trust.

## HTTPS on a home network

1. Reserve the phone's IP address in the router. Generate a locally trusted certificate and key with `mkcert -cert-file norden.pem -key-file norden-key.pem 192.168.0.8`, using your phone’s IP. Set up mkcert’s local CA first with `mkcert -install`. Install only the public root certificate on each client that should trust this site. Keep the CA private key on the machine where you created it. [mkcert documentation](https://github.com/FiloSottile/mkcert)
2. Copy the server certificate and server key to Termux, for example under `~/norden/tls/`. Restrict the key with `chmod 600 ~/norden/tls/norden-key.pem`.
3. In `$PREFIX/etc/nginx/alcatel-web.conf`, add these directives to the Norden `server` block. Replace the path with an absolute path. Keep the existing `/api/` block and its forwarded scheme and address headers.

```nginx
listen 8443 ssl;
ssl_certificate /data/data/com.termux/files/home/norden/tls/norden.pem;
ssl_certificate_key /data/data/com.termux/files/home/norden/tls/norden-key.pem;
```

4. Run `nginx -t -c "$PREFIX/etc/nginx/alcatel-web.conf"` and then `nginx -s reload -c "$PREFIX/etc/nginx/alcatel-web.conf"`. Open `https://192.168.0.8:8443` and sign in. Set `NORDEN_REQUIRE_HTTPS=1` in `~/norden/server.env` and redeploy or restart the Norden API if you want to block private access over HTTP while leaving the shared household pages available. [Nginx HTTPS guide](https://nginx.org/en/docs/http/configuring_https_servers.html)

## HTTPS on a VPS

Point a domain name such as `norden.example.com` at the VPS, install Caddy, and allow ports 80 and 443 through the firewall. Keep the Python backend on its default loopback address. Run it as a dedicated user with a private data directory and start it with `NORDEN_PUBLIC_HOSTS=norden.example.com NORDEN_REQUIRE_HTTPS=1 NORDEN_DISABLE_LAN_MONITOR=1 python server.py --db /path/to/norden.sqlite3`. This disables local device checks on the VPS. For a persistent installation set the same variables in your service manager. Use the following Caddyfile with the absolute path to your frontend build.

```caddyfile
norden.example.com {
    handle /api/* {
        reverse_proxy 127.0.0.1:8091 {
            header_up X-Forwarded-Proto {scheme}
            header_up X-Forwarded-For {remote_host}
        }
    }
    handle {
        root * /srv/norden/dist
        try_files {path} /index.html
        file_server
    }
}
```

Caddy obtains and renews the public certificate and redirects HTTP to HTTPS. Use a private VPN or put an access gate on the whole site if only household members should access it. Anyone who can reach an unrestricted public deployment can still edit shared household pages. [Caddy automatic HTTPS](https://caddyserver.com/docs/automatic-https)

## Server display name

At startup, Norden uses the Android marketing name when available, otherwise it uses the Android manufacturer and model or the hostname of a non-Android server. If the detected name is missing or generic, Norden displays **Norden server**.

On Termux, write a custom name to `~/norden/server-name`, for example `printf '%s\n' 'Household Hub' > ~/norden/server-name`, then redeploy or restart the Norden service. Remove the file or leave it empty to restore automatic detection. For a regular Python installation, set `NORDEN_SERVER_NAME` in the service environment and restart it.

## Design asset

`public/norden-kitchen.webp` was generated with the built-in ImageGen tool and encoded as WebP for deployment.

> Create a single realistic editorial architecture photograph for a premium Nordic household dashboard cover, wide horizontal landscape 3:2. A serene Scandinavian kitchen, dark muted evergreen built-in cabinetry on the left in shadow, beautiful daylight from a tall window on the right, honey oak countertops and a pale limestone kitchen island with two green pears and simple ceramic bowls, one leafy olive branch, refined minimalism and physical texture, photographed on a real architectural editorial shoot. Composition has deepest dark pine-green shadows on the left third, main photograph interest centered towards the right, calm natural shadows and highlights. No people, no text, no logos, no graphic elements, no collage, no UI. Sophisticated color grading, restrained and quiet, not stock-smiling generic.
