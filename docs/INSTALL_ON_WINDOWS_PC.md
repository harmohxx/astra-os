# Installing ASTRA OS on a Windows PC

This guide covers installing the full **ASTRA OS** amd64 hybrid ISO (`astra-os-amd64.hybrid.iso`) onto a PC that currently runs Windows 10 or 11 — either **alongside Windows (dual-boot)** or **replacing Windows completely**.

> **Important:** Installing an OS modifies disk partitions and boot configuration. Back up all important files first.

## 1. Build or obtain the ISO

Build the ISO via GitHub Actions (`.github/workflows/build-iso.yml` — push a `v*` tag or run via `workflow_dispatch`) or on a Debian/Linux machine with `live-build`:

```bash
sudo bash build/build_iso.sh
```

Verify the SHA-256 checksum in Windows PowerShell before flashing:

```powershell
Get-FileHash .\astra-os-amd64.hybrid.iso -Algorithm SHA256
Get-Content .\astra-os-amd64.hybrid.iso.sha256
```

## 2. Create a bootable USB drive on Windows

Use an **8 GB or larger** USB flash drive (all data on the USB drive will be erased):

- **Rufus** (recommended): Select `astra-os-amd64.hybrid.iso`, set Partition scheme to `GPT` (UEFI) or `MBR` (Legacy BIOS), and write in **DD Image mode** if prompted.
- **Ventoy**: Install Ventoy on the USB drive and copy `astra-os-amd64.hybrid.iso` onto it.
- **balenaEtcher**: Flash `astra-os-amd64.hybrid.iso` directly to the USB drive.

## 3. Prepare Windows before rebooting

1. **BitLocker / Device Encryption:** If enabled on `C:`, suspend or decrypt it (or make sure you have the 48-digit recovery key saved externally) before shrinking partitions or modifying boot settings.
2. **Fast Startup / Hibernation:** Disable **Fast Startup** in Windows (*Control Panel → Power Options → Choose what the power buttons do*) and run a full shutdown (`shutdown /s /t 0`) so Windows NTFS partitions are cleanly unmounted.
3. **If dual-booting:** Open **Disk Management** (`diskmgmt.msc`), right-click `C:`, choose **Shrink Volume**, and leave unallocated space (at least **40 GB** recommended for a comfortable desktop install).
4. **If your SSD does not appear in the installer:** Some Intel laptops ship with **Intel RST / VMD** enabled in UEFI firmware. Switching storage mode to **AHCI** lets Linux see the NVMe/SATA drive (note: if keeping Windows, prepare Windows for AHCI first or it may fail to boot until switched back).
5. **Secure Boot:** The ISO includes Debian's `shim-signed` and `grub-efi-amd64-signed` bootloader chain so UEFI Secure Boot can stay enabled on standard Windows PCs. If a motherboard blocks booting (or you use a custom unsigned kernel), disable Secure Boot temporarily in UEFI settings.

## 4. Boot from the USB drive

Reboot and press your PC's boot-menu key (`F12`, `F11`, `F9`, `F8`, or `Esc` depending on vendor). Choose the **UEFI** entry for your USB drive.

After a **3-second** ASTRA OS boot menu (which also provides a safe mode option if needed), the USB automatically boots through the silent **ASTRA OS graphical splash screen** (Plymouth — no scrolling boot logs) and opens the **ASTRA OS Setup** wizard directly for language, timezone, keyboard, disk setup, and user account registration.

If you want to explore the desktop first, simply close the setup wizard — you can relaunch it anytime from the **Install ASTRA OS** desktop icon.

## 5. Complete the ASTRA OS Setup Wizard (Calamares)

Before opening Calamares, the USB performs a quick automatic preflight check and shows a warning **only** if it detects **BitLocker**, **Intel RST/VMD**, or a **< 200 MB Windows EFI partition**. Otherwise, it launches the wizard directly.

The live installer works offline and does not modify your disk until you confirm the installer summary.

### Option A — Dual-boot alongside Windows

- Choose **Install alongside** (or **Manual partitioning** for full control).
- **Windows 100 MB EFI partition note:** Windows normally creates a **100 MB** EFI System Partition (ESP). You can reuse it *without formatting* if it has enough free space, or for extra safety in **Manual partitioning** leave the Windows ESP untouched and create a separate **512 MB FAT32** partition mounted at `/boot/efi` with the `boot` / `esp` flag.
- `os-prober` and `GRUB_DISABLE_OS_PROBER=false` are enabled by default in ASTRA OS so **Windows Boot Manager** is automatically added to the GRUB boot menu (5-second timeout).

### Option B — Full install (replace Windows)

- Choose **Erase disk** on the target drive.
- Optional: Check **Encrypt system** (uses **LUKS1**, supported cleanly by Debian Bookworm's GRUB 2.06).
- Pick `ext4` (default), `btrfs`, or `xfs`, and choose your swap option.

## 6. Post-install notes

- **Re-enabling Windows entry if missing:** Boot into ASTRA OS and run:
  ```bash
  sudo os-prober && sudo update-grub
  ```
- **32-bit Windows apps (`.exe`):** 64-bit `wine`/`wine64` and `winetricks` are preinstalled. To add 32-bit Windows app support and refresh ClamAV/Suricata definitions when online:
  ```bash
  astra-extras all
  ```
- **Included everyday utilities:** `Synaptic` (GUI package manager), `Timeshift` (system snapshots), `GParted`, `LibreOffice`, `VLC`, `Evince`, `Papirus-Dark` icons, `Inter` font, `zram` (`zstd`), and `power-profiles-daemon`.
- **Live vs. installed credentials:** No default login autologin is enabled on the installed system; you create your own user and sudo password during installation.
