# Debian live-build foundation

This directory defines ASTRA's Debian stable live ISO profile. It installs a
small XFCE desktop, NetworkManager, the ASTRA local API, and functional ASTRA
Eye, Command, Sentinel, Connect, and God's Eye launchers. The Eye background
is bundled in the image, so generated tactical maps remain offline-capable.

Build only inside a disposable Linux/WSL2 environment:

```bash
cd build/live-build
sudo lb clean --purge
sudo lb config
sudo lb build
```

`lb build` creates ISO artifacts in this directory. Do not run an installer
against a physical drive during development.

The ASTRA service/application hooks expect this repository to be available as
`/opt/astra-src` in the live-build chroot. They install the local API, a
least-privilege service account, application sources, desktop launchers, and
the offline map imagery. Run `python3 tools/validate_live_profile.py` before a
Linux build, then build and boot the image in QEMU before calling it a verified
installed system.
