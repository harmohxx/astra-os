# ASTRA background services

`astra-services.service` runs the real local record API on `127.0.0.1:8765`.
It is intentionally loopback-only and uses systemd state-directory isolation.

Installation is **BLOCKED** until the Debian package/build integration exists:

1. Install `astra_api.py` and `astra_services.py` in `/usr/lib/astra/` with mode
   `0750` and ownership `root:astra`.
2. Create an `astra` system user/group without login access.
3. Install the unit in `/etc/systemd/system/`, then run `systemctl daemon-reload`
   and `systemctl enable --now astra-services`.
4. Verify with `curl http://127.0.0.1:8765/health`.

Do not expose this development API on a network interface until transport
security, CSRF protections, user-session policy, and review are complete.
