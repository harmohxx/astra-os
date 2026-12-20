#include <tunables/global>

# ASTRA OS AppArmor profile for the unified control CLI.
profile astra_ctl /opt/astra/astra_ctl.py flags=(attach_disconnected) {
  #include <abstractions/base>
  #include <abstractions/python>
  #include <abstractions/nameservice>

  /opt/astra/** r,
  /etc/astra/** r,
  /usr/lib/astra/** r,
  /usr/bin/python3* ix,
  /var/lib/astra/ rwk,
  /var/lib/astra/** rwk,
  /tmp/** rwk,

  owner @{HOME}/.local/share/astra/ rwk,
  owner @{HOME}/.local/share/astra/** rwk,

  network inet stream,
  network inet6 stream,

  deny /etc/shadow r,
  deny /etc/gshadow r,
}
