# Remote access to Norden

Use one of these paths to reach Norden away from home. Both keep the shared dashboard behind an access policy without forwarding a port on the home router.

| Service | Norden on an Android phone | Norden on a Linux VM or VPS |
| --- | --- | --- |
| **Tailscale** | Run the Tailscale app on the host phone, or use a Linux subnet router on the same LAN. | Run Tailscale on the host. Use its IP for private HTTP or Tailscale Serve for private HTTPS. |
| **Twingate** | Run a Linux Connector on a separate machine that can reach the phone’s Wi-Fi address. Use the Twingate app on the device that opens Norden. | Run a Connector on the VPS or on a nearby Linux host that can reach the web endpoint. |

Remote-access accounts decide who can reach Norden. Norden accounts still decide who can see private Finance and Health data. See the [security advisory](../SECURITY.md) for the difference between tunnel encryption and HTTPS.

## Tailscale

### Android host

1. Verify that Norden opens from another device on the home LAN. Install the official [Tailscale Android app](https://tailscale.com/docs/install/android) on the host phone. Tailscale documents Android 8.0 or newer. Sign in to your tailnet and accept Android’s VPN permission.
2. Copy the host phone’s Tailscale IPv4 address from the app or the Tailscale admin console. It will look like `100.101.102.103`. Add that exact address to `~/norden/server.env` in Termux, preserving any existing settings. If the file already has a host list, append the address to the same comma-separated value.

   ```bash
   NORDEN_PUBLIC_HOSTS=100.101.102.103
   ```

   This line belongs in the file. Install a fresh release or reboot the phone if Termux:Boot is configured. Nginx’s default `listen 8080;` accepts connections on available interfaces, including Tailscale. If your configuration binds only to the Wi-Fi address, configure it to listen on the Tailscale path and test Nginx before reloading.
3. Install Tailscale on the remote device and sign in using an account allowed in the tailnet. In the tailnet policy, grant only the intended household identities access to the phone’s Tailscale IP on TCP `8080`, or TCP `8443` for HTTPS. Review existing broad rules because Tailscale grants are additive. See the [grants reference](https://tailscale.com/docs/reference/syntax/grants).
4. From mobile data or another network, open `http://100.101.102.103:8080`, substituting the phone’s Tailscale IP. If `NORDEN_REQUIRE_HTTPS=1` is enabled, private features require HTTPS. To use local HTTPS with this URL, include the Tailscale IP when generating the server certificate and install the CA on the remote device. Follow the [home HTTPS steps](deployment.md#4-enable-https-on-the-home-network-if-desired).

### Linux VM or VPS host

1. [Install Tailscale for Linux](https://tailscale.com/docs/install/linux). Run `sudo tailscale up` and follow the authentication link. Check the node’s address with `tailscale ip -4`.
2. For private HTTP, configure the Caddy site in the [Linux deployment guide](deployment.md#3-configure-caddy) with a site label such as `http://100.101.102.103:8080` and a `bind 100.101.102.103` directive inside the site block. Put the actual Tailscale IP in `NORDEN_PUBLIC_HOSTS` and restrict the Tailscale policy to the intended users and TCP port. An HTTP-only endpoint requires `NORDEN_REQUIRE_HTTPS` to be unset or `0` for Finance and Health. Skip to the test below if HTTP is all you need.
3. For private browser-trusted HTTPS, enable MagicDNS and HTTPS certificates for the tailnet. Use the site label `http://:8080` and `bind 127.0.0.1` to make the Caddy site accept the tailnet hostname on loopback only. Keep the handlers from the Linux deployment guide. In this dedicated Serve block, set `header_up X-Forwarded-Proto https` in the API handler. Tailscale terminates HTTPS before this local hop. Keep the incoming `Host` and the other proxy settings. Validate and reload Caddy.
4. Start Serve using the first two commands below, then copy the full `.ts.net` hostname from its output. Set `NORDEN_PUBLIC_HOSTS` to that hostname in `/etc/norden.env`, keep `NORDEN_REQUIRE_HTTPS=1`, and run the last command to restart the API. Use a tailnet access policy granting the intended household identities TCP `443` on the node. Test the printed HTTPS URL from another tailnet device.

   ```bash
   sudo tailscale serve --bg http://127.0.0.1:8080
   tailscale serve status
   sudo systemctl restart norden
   ```

**Test each endpoint you enable.** From another tailnet device, open the full URL and check `/api/health`. If this is a private-only deployment, remove any public listener for Norden and leave the Python API on loopback.

   See [Tailscale Serve](https://tailscale.com/docs/reference/tailscale-cli/serve) and [Tailscale HTTPS](https://tailscale.com/docs/how-to/set-up-https-certificates). Use Serve for private access. Funnel publishes a service to the Internet.

### Reach an older phone through a Linux subnet router

If the phone cannot run Tailscale, install it on an always-on Linux system on the home LAN. Configure IPv4 forwarding and advertise only the phone’s IPv4 address as a host route.

```bash
printf '%s\n' 'net.ipv4.ip_forward = 1' | sudo tee /etc/sysctl.d/99-norden-tailscale.conf
sudo sysctl --system
sudo tailscale set --advertise-routes=192.168.0.8/32
```

Replace `192.168.0.8` with the phone’s reserved LAN address. Approve the route in the Tailscale admin console. Grant access only to the phone’s address and the chosen web port. Linux clients may need `sudo tailscale set --accept-routes=true`. Remote clients open the phone’s normal LAN URL. With HTTP, the hop from the subnet router to the phone is unencrypted. For the current route approval and client steps, see [Tailscale subnet routers](https://tailscale.com/docs/features/subnet-routers).

## Twingate

### Choose where to run the Connector

- **Norden on Android** — Leave Nginx and Norden in Termux. Put the Connector on an always-on Linux computer or VM on the home LAN. The Android app is a client. Twingate’s supported Connector options are a Linux system service or an OCI container. See the [Connector platform requirements](https://www.twingate.com/docs/connector-deployment).
- **Norden on a VPS** — Install the Connector on the VPS or another Linux host with a route to the VPS’s private interface. Bind the Caddy web listener to a reachable private IP and use firewall rules that allow the Connector. Point the Resource at this web listener, not the Python loopback API. A VPS Connector cannot reach a home phone’s private IP unless you have separately established a route to that home network.

Test from the Connector host before creating the Resource. For a Docker Connector, also confirm the container can reach the same address. Replace the demo IP and port with the Norden endpoint you plan to use.

```bash
curl --fail --show-error http://192.168.0.8:8080/api/health
```

### Install and grant access

1. Sign in to the Twingate Admin Console. Create a **Remote Network** for the location where the Connector can reach Norden.
2. In that Remote Network, choose **Add Connector**. Select the Linux systemd or Docker deployment option, generate the Connector tokens, and run the deployment command supplied by the console on the chosen Linux host. Check that the Connector is online. Keep the tokens private. See [Connector deployment on Linux](https://www.twingate.com/docs/connectors-on-linux).
3. Add a **Resource** named `Norden`. Choose the Remote Network you just configured. Set the address to the phone or VPS’s private IPv4 address, or use a hostname that the Connector can resolve to the private endpoint. Add a TCP port restriction for `8080` with HTTP, `8443` for the Android HTTPS example, or the HTTPS port you configured on the VPS. Add only the household group that needs access. See [Twingate Resources and port restrictions](https://www.twingate.com/docs/resources).
4. Install the [Twingate client](https://www.twingate.com/download) on each device that will open Norden, including Android if supported by that device. Check the current [client OS requirements](https://help.twingate.com/articles/1900346829-twingate-client-system-requirements-and-supported-operating-systems). Sign in to the correct Twingate network and open the same IP or hostname and port you entered as the Resource.
5. For HTTPS, use a certificate that matches the Resource address or hostname and is trusted by the client browser. If you use a new hostname, add it to Norden’s `NORDEN_PUBLIC_HOSTS` setting as well. Test from outside the LAN after connecting the Twingate client.

If the app works from the Connector host but not from the remote client, check the Connector’s status, Resource port restrictions, assigned group, and DNS. If the dashboard loads but saves or sign-in fail, check the public host allowlist and the forwarded scheme at Nginx or Caddy. [Twingate quick start](https://www.twingate.com/docs/quick-start)
