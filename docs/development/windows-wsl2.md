# Windows and WSL2 development environment

ASTRA ISO and kernel builds run in Linux, not directly in PowerShell. Use WSL2
Ubuntu with at least 80 GB free disk space and 8 GB RAM/swap available to WSL.

```bash
sudo apt-get update
sudo apt-get install -y git docker.io qemu-system-x86 live-build debootstrap xorriso squashfs-tools python3 build-essential bc bison flex libelf-dev libssl-dev busybox-static
sudo usermod -aG docker "$USER"
```

Restart the WSL session after changing the Docker group. Use Docker BuildKit for
kernel artifacts and QEMU only for disposable VM images. Never point installer
or partitioning commands at Windows disks.

For a 4 GB host, allocate a small WSL memory limit and build one target at a
time. Prefer the minimal live profile before enabling desktop or optional tools.

Verify the environment before building:

```bash
bash build/scripts/preflight.sh
```
