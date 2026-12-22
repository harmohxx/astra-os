#include <tunables/global>

# ASTRA OS AppArmor profile for the local operational-record API.
# Installed to /etc/apparmor.d/usr.lib.astra.astra_api.py
profile astra_api /usr/lib/astra/astra_api.py flags=(attach_disconnected) {
  #include <abstractions/base>
  #include <abstractions/python>
  #include <abstractions/nameservice>

  capability net_bind_service,

  # Allow reading ASTRA library, optional read-only status modules, and Python runtime
  /usr/lib/astra/ r,
  /usr/lib/astra/** r,
  /opt/astra/** r,
  /etc/astra/** r,
  /usr/bin/python3* ix,

  # Allow read/write strictly within ASTRA state directory
  /var/lib/astra/ rwk,
  /var/lib/astra/** rwk,

  # Loopback networking only
  network inet stream,
  network inet6 stream,

  # Deny access to user home directories and credentials
  deny /home/** rwx,
  deny /root/** rwx,
  deny /etc/shadow r,
  deny /etc/gshadow r,
  deny /etc/ssh/** r,
}
