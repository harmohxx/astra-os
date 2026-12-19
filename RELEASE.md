# Release checklist

1. Build from a pinned, reviewed kernel source revision in a clean environment.
2. Record toolchain versions and generate an SBOM.
3. Build kernel and initramfs, then verify `SHA256SUMS`.
4. Sign release artifacts with an offline-managed release key and publish the
   public key and revocation procedure.
5. Run `python3 tools/astra_validator.py` and `tools/qemu_smoke_test.sh`.
6. Test the exact artifact on supported hardware with secure boot and TPM policy
   where applicable.
7. Obtain independent security review and publish known limitations.
