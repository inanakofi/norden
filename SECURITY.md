# Security advisory

Norden is designed for a household that operates its own server. Anyone who can reach the shared tools can read and edit household data. Finance and Health require a local account and are scoped to the signed-in user. The owner can manage accounts. A person with administrative access to the host can read the SQLite database and its backups.

## Choose how to expose Norden

| Setup | What it protects | What to configure |
| --- | --- | --- |
| **Local HTTP** | Accounts restrict access to Finance and Health inside Norden. HTTP traffic can be read or modified in transit by parties with that network access. | Use a trusted private LAN. Keep the app away from guest Wi-Fi and other untrusted devices. Leave router port forwarding off. |
| **Local HTTPS** | A browser that trusts your local CA verifies the server and encrypts traffic to it. | Install the CA’s public certificate on authorized devices and protect the CA private key. Enable `NORDEN_REQUIRE_HTTPS=1` for private features. |
| **Remote access through Tailscale or Twingate** | The service authenticates remote clients and encrypts traffic along its tunnel. A separate gateway or Connector may still reach Norden over an HTTP hop on your LAN. | Grant only household members access to Norden’s address and web port. Use HTTPS inside the tunnel when possible, particularly for Finance and Health. |
| **Internet-facing HTTPS** | A browser with a valid certificate encrypts traffic to the configured hostname. Anyone who can reach the site can still use shared tools unless you add site-wide access control. | Put the whole site behind a private VPN or access gate if it is for household use. Keep Python on loopback and enable `NORDEN_REQUIRE_HTTPS=1`. |

See [Android and VPS HTTPS setup](docs/deployment.md) and [Tailscale and Twingate setup](docs/remote-access.md). For background, see [OWASP’s TLS guidance](https://cheatsheetseries.owasp.org/cheatsheets/Transport_Layer_Security_Cheat_Sheet.html).

## Protect accounts and data

- Generate the first owner code in the host terminal. Enter it only on your own installation. Share invitations privately, and use unique passwords for each account.
- Keep the database, backups, TLS private keys, and any Connector credentials in private storage. Avoid publishing them or including them in a release archive. Exported calendar files may contain private subscription names.
- Forward only the intended web endpoint. Keep the API listener `127.0.0.1:8091` and services such as SSH and Syncthing outside any web-only grant. On a public VPS, set `NORDEN_DISABLE_LAN_MONITOR=1` unless you have a specific private network monitoring need.
- Keep the host OS, Termux packages, Python, Node.js build dependencies, and any remote-access clients or Connectors updated. Older phones without security updates are better suited to trusted private networks.
- Terminate HTTPS at the local reverse proxy. Keep the original `Host` and have the proxy set trusted forwarded headers from the actual connection. Add the expected browser hostname to `NORDEN_PUBLIC_HOSTS` when using a named proxy endpoint.
- If you retire a device or account, revoke its remote access and disable the Norden member or reset the password to end existing sessions.

## Report a vulnerability

Use the repository’s private vulnerability reporting option if the maintainer has enabled it. Otherwise, contact the maintainer privately through the project’s published contact channel. Include the version or commit, affected feature, impact, and enough details to reproduce it on a disposable installation. Keep credentials and real household, finance, or health records out of reports.
