# Deploy Norden

Choose the host that will store the household database.

| Host | Frontend | Typical URL |
| --- | --- | --- |
| [Android phone](#deploy-on-android) | Nginx in Termux | `http://192.168.0.8:8080` |
| [Linux VM on your LAN](#deploy-on-a-linux-vm-or-vps) | Caddy on a private address | `http://192.168.0.20:8080` |
| [VPS](#deploy-on-a-linux-vm-or-vps) | Caddy with HTTPS or a private access service | `https://norden.example.com` |

The shared tools work immediately. [Generate an owner setup code](#generate-the-owner-setup-code) to enable accounts for Finance and Health. Read the [security advisory](../SECURITY.md) before making the dashboard reachable outside your household.

## Deploy on Android

### 1. Install and prepare Termux

1. Connect the phone to your home Wi-Fi. In the router settings, reserve the phone’s IPv4 address so its dashboard URL stays the same.
2. Install Termux from [F-Droid](https://f-droid.org/packages/com.termux/) or the [official GitHub releases](https://github.com/termux/termux-app/releases). Open it and wait for the initial setup. For installation variants and Android compatibility, see the [Termux installation notes](https://github.com/termux/termux-app#installation).
3. Update Termux and install Nginx, Python, and the tools used by the deployment script.

   ```bash
   pkg update
   pkg upgrade
   pkg install nginx python python-pip curl util-linux
   ```

4. If you want Norden to start after a reboot, install [Termux:Boot](https://github.com/termux/termux-boot) from the same source as Termux, then open the add-on once. On a dedicated server phone, allow Termux to run in the background if Android suspends it. To keep it awake while serving, run `termux-wake-lock` in Termux. This increases battery use.

### 2. Build and transfer a release

On a computer, open the project root in Bash. Install Python 3.9 or newer and a Node.js version supported by Vite. Use Node.js 20.19+ on the 20.x line or 22.12 and newer.

```bash
npm ci
npm run build
python -m pip download --only-binary=:all: --no-deps -r requirements.txt
tar -czf norden-release.tar.gz dist deploy.sh server.py accounts.py finance.py \
  health.py private_input.py calendar_export.py waitress-3.0.2-py3-none-any.whl
```

Transfer `norden-release.tar.gz` to the phone. If you put it in Android’s Downloads folder, run the following in Termux. Grant storage permission when asked. The release and its database will live in Termux’s private storage.

```bash
termux-setup-storage
cp "$HOME/storage/downloads/norden-release.tar.gz" "$HOME/"
```

### 3. Configure and start Nginx and Norden

In Termux, unpack into a new release directory and run the installer.

```bash
release="$HOME/norden/releases/$(date +%Y%m%d-%H%M%S)"
mkdir -p "$release"
tar -xzf "$HOME/norden-release.tar.gz" -C "$release"
cd "$release"
bash deploy.sh
```

The installer creates or updates `$PREFIX/etc/nginx/alcatel-web.conf`. Nginx serves the built frontend on port `8080` and forwards `/api/` to Python on `127.0.0.1:8091`. Use the installer to start this Nginx configuration. If a different server already owns port `8080`, resolve the conflict before proceeding. The installer defaults to `192.168.0.0/24` and router `192.168.0.1`. Use your actual subnet and router if they differ.

```bash
# Example for a different LAN. Run from the unpacked release directory.
NORDEN_LAN=192.168.1.0/24 NORDEN_ROUTER=192.168.1.1 bash deploy.sh
```

Verify locally, then open `http://PHONE_IP:8080` from another device on the same Wi-Fi. Replace `PHONE_IP` with the address shown in the phone’s Wi-Fi settings.

```bash
nginx -t -c "$PREFIX/etc/nginx/alcatel-web.conf"
curl -fsS http://127.0.0.1:8080/api/health
```

A working API returns `{"status":"ok"}`. To review backend startup errors, run `tail -n 50 ~/norden/run/api.log`. If the phone responds locally but a client cannot connect, verify the phone IP and check whether the router isolates Wi-Fi clients or guest networks. An API response asking you to use the local address usually means the requested host or subnet is missing from the configuration.

### 4. Enable HTTPS on the home network if desired

Use a local CA for a reserved private IP. Each browser device must trust that CA. The following example uses `192.168.0.8`. Replace it with your phone’s address. See the [mkcert documentation](https://github.com/FiloSottile/mkcert) and [Nginx HTTPS guide](https://nginx.org/en/docs/http/configuring_https_servers.html).

1. On your computer, install mkcert and generate the certificate.

   ```bash
   mkcert -install
   mkcert -cert-file norden.pem -key-file norden-key.pem 192.168.0.8
   mkcert -CAROOT
   ```

2. Copy the server certificate and key into `~/norden/tls/` on the phone. Restrict the server key with `chmod 600 ~/norden/tls/norden-key.pem`. Install only `rootCA.pem` from the directory printed by mkcert on client devices that should trust the site. Keep `rootCA-key.pem` on the computer that created the CA.
3. In `$PREFIX/etc/nginx/alcatel-web.conf`, add these lines to the existing Norden `server` block. Use the absolute certificate paths for this Termux installation. Keep the existing `/api/` proxy, including `X-Forwarded-Proto $scheme` and `Host $http_host`.

   ```nginx
   listen 8443 ssl;
   ssl_certificate /data/data/com.termux/files/home/norden/tls/norden.pem;
   ssl_certificate_key /data/data/com.termux/files/home/norden/tls/norden-key.pem;
   ```

4. Test, reload, and verify `https://PHONE_IP:8443/api/health` in a browser that trusts the CA.

   ```bash
   nginx -t -c "$PREFIX/etc/nginx/alcatel-web.conf"
   nginx -s reload -c "$PREFIX/etc/nginx/alcatel-web.conf"
   ```

You can leave guest tools available on port `8080` and require HTTPS for accounts, Finance, and Health. Add `NORDEN_REQUIRE_HTTPS=1` to `~/norden/server.env`, preserving any other settings. Apply it by installing a fresh release or restarting the phone if Termux:Boot is configured. Generate the owner code in Termux and enter it in the HTTPS browser session.

## Deploy on a Linux VM or VPS

These examples assume systemd and a standard Caddy package installation. On a local VM, use a bridged adapter or another network mode that gives the household a route to the VM’s private IP. On a VPS, decide whether the site should be available through a private access service or a public HTTPS endpoint before setting firewall rules.

### 1. Install dependencies and build

Install Python 3.9 or newer, virtual environment support, and curl. On Debian or Ubuntu, run `sudo apt update` and `sudo apt install python3 python3-venv curl`. Install [Node.js](https://nodejs.org/en/download) with the version listed in the Android build section and follow the [Caddy installation instructions](https://caddyserver.com/docs/install) for your distribution. In the Norden checkout, run `npm ci` followed by `npm run build`.

The following commands use `/srv/norden` for the application and a dedicated system account. Run them from the checkout on a fresh server, or adapt the paths if you already have a deployment.

```bash
sudo useradd --system --user-group --home-dir /var/lib/norden --shell /usr/sbin/nologin norden
sudo install -d -m 0755 /srv/norden
sudo install -m 0644 server.py accounts.py finance.py health.py private_input.py \
  calendar_export.py requirements.txt /srv/norden/
sudo cp -a dist /srv/norden/
sudo python3 -m venv /srv/norden/.venv
sudo /srv/norden/.venv/bin/python -m pip install -r /srv/norden/requirements.txt
```

### 2. Create the API service

Save this as `/etc/systemd/system/norden.service`. Systemd creates `/var/lib/norden` for the private database. Only the reverse proxy on the same machine should reach Python’s loopback listener.

```ini
[Unit]
Description=Norden household API
After=network.target

[Service]
User=norden
Group=norden
WorkingDirectory=/srv/norden
StateDirectory=norden
StateDirectoryMode=0700
UMask=0077
EnvironmentFile=-/etc/norden.env
ExecStart=/srv/norden/.venv/bin/python /srv/norden/server.py --db /var/lib/norden/norden.sqlite3
Restart=on-failure

[Install]
WantedBy=multi-user.target
```

Create `/etc/norden.env` with settings for the URL you chose. On a LAN you can list the VM’s actual IP or hostname. On a VPS with a domain, use the real domain. For a private-only endpoint, follow the host and scheme settings in [Remote access](remote-access.md).

```ini
# Example VPS settings
NORDEN_PUBLIC_HOSTS=norden.example.com
NORDEN_REQUIRE_HTTPS=1
NORDEN_DISABLE_LAN_MONITOR=1
```

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now norden
curl -fsS http://127.0.0.1:8091/api/health
```

### 3. Configure Caddy

Add this block to `/etc/caddy/Caddyfile`. Replace the hostname with your domain. Point its public DNS to the VPS and allow inbound TCP `80` and `443` for Caddy’s automatic certificate issuance and renewal. For a LAN-only VM using HTTP, replace the site label `norden.example.com` with `http://192.168.0.20:8080`, using the VM’s actual private IP. Set `NORDEN_PUBLIC_HOSTS` to that IP and omit `NORDEN_REQUIRE_HTTPS=1` if you want private features to work over LAN HTTP.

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

```bash
sudo caddy validate --config /etc/caddy/Caddyfile
sudo systemctl enable --now caddy
sudo systemctl reload caddy
curl -fsS https://norden.example.com/api/health
```

Use the actual URL in the final command. For LAN HTTP, limit inbound access to your LAN. For household-only VPS access, use a private access service or put an access gate in front of the entire site. See [Caddy automatic HTTPS](https://caddyserver.com/docs/automatic-https) and the [security advisory](../SECURITY.md).

For **LAN HTTPS on a VM**, use a site label such as `https://192.168.0.20:8443` and add `tls internal` inside that site block. Add the VM address to `NORDEN_PUBLIC_HOSTS`, enable `NORDEN_REQUIRE_HTTPS=1` if desired, and restart Norden. After Caddy starts, install its local CA’s public certificate on the client devices. On a standard Linux package install, that certificate is usually `/var/lib/caddy/.local/share/caddy/pki/authorities/local/root.crt`. See [Caddy’s internal CA and trust setup](https://caddyserver.com/docs/automatic-https#local-https).

## Generate the owner setup code

Run one of these commands in the **server terminal**, using the same database as the running app. The code appears in that terminal. Keep it private until you enter it in the browser.

**On Android in Termux**

```bash
cd "$HOME/norden/current"
PYTHONPATH="$PWD/vendor" python server.py --db "$HOME/norden/data/norden.sqlite3" --setup-code
```

**On a Linux VM or VPS configured above**

```bash
sudo -u norden /srv/norden/.venv/bin/python /srv/norden/server.py \
  --db /var/lib/norden/norden.sqlite3 --setup-code
```

**In a local development checkout**

```bash
python server.py --db norden.sqlite3 --setup-code
```

1. Copy the code from the terminal. Open **Account** in Norden, or open `/#account` at the dashboard URL.
2. Enter the code and choose a username, display name, and password. Use a unique password with at least 15 characters.
3. The code expires after **30 minutes** and can be used once. If it expires, run the generation command again. A new code replaces an unused one.
4. To add members, sign in as the owner and use **Account → Invite member**. Share the username and invitation code privately. Invitations expire after **24 hours**.

If owner setup is already complete, the setup command reports that an owner exists. For password recovery, run the same command interactively with `--reset-password USERNAME` in place of `--setup-code`. This ends the account’s existing sessions.

## Updates and backups

- **Android** — Unpack each new release into a fresh directory and run `bash deploy.sh` with your LAN settings. The live database is `~/norden/data/norden.sqlite3`. The installer updates `~/norden/data/pre-deploy-backup.sqlite3` before each deployment.
- **Linux** — Back up the database, build the frontend from the new checkout, update the Python code, dependencies and `dist/`, then run `sudo systemctl restart norden`. Verify the dashboard and `/api/health`. For service failures, use `sudo journalctl -u norden -u caddy -n 50`.

To take a live backup on Linux, run the SQLite command below after installing the `sqlite3` CLI. This uses SQLite’s online backup API. Choose a new filename and copy the backup to protected storage before upgrades. On Android, use the same approach after `pkg install sqlite`, substituting your Termux database path and a backup path inside the Termux home folder. See the [SQLite backup documentation](https://www.sqlite.org/backup.html).

```bash
sudo -u norden sqlite3 /var/lib/norden/norden.sqlite3 \
  ".backup /var/lib/norden/norden-before-update.sqlite3"
```
