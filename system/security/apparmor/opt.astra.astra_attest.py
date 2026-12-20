#include <tunables/global>

# ASTRA OS AppArmor profile for boot integrity & TPM 2.0 attestation collector.
profile astra_attest /opt/astra/attest/astra_attest.py flags=(attach_disconnected) {
  #include <abstractions/base>
  #include <abstractions/python>

  /opt/astra/attest/** r,
  /etc/astra/** r,
  /etc/nftables.conf r,
  /etc/sysctl.d/99-astra-hardening.conf r,
  /etc/audit/rules.d/99-astra.rules r,
  /opt/astra/astra_ctl.py r,
  /usr/lib/astra/** r,
  /sys/firmware/efi/efivars/ r,
  /sys/firmware/efi/efivars/SecureBoot-* r,
  /sys/firmware/efi/efivars/SetupMode-* r,
  /dev/tpm0 rw,
  /dev/tpmrm0 rw,
  /usr/bin/python3* ix,
  /usr/bin/tpm2_pcrread ix,
  /usr/bin/tpm2_getcap ix,
  /usr/bin/mokutil ix,
  /var/lib/astra/attestation/ rwk,
  /var/lib/astra/attestation/** rwk,

  deny /home/** rwx,
  deny /etc/shadow r,
  deny /etc/ssh/** r,
  deny network,
}
