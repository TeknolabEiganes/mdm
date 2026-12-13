# Setup of TeknoLab Computers

## Preparing a new computer

Follow these steps to install the OS on a fresh machine.

### Create the installer USB

- Download the latest EndeavourOS ISO from the [official site](https://endeavouros.com/).
- Flash the ISO to a USB drive (e.g. with BalenaEtcher or another USB imaging tool).
- Reboot and enter the BIOS/UEFI; disable Secure Boot if it blocks booting the USB.
- Boot from the live USB and start the EndeavourOS installer.

### Installation (EndeavourOS)

- Launch the installer: on the live desktop, open the EndeavourOS installer (Calamares) from the desktop shortcut or application menu.
- When prompted for installation mode, choose Online (preferred) instead of Offline.
- Location: set language to English (UK); leave the region as detected.
- Keyboard: choose Norwegian layout (usually the default in Norway).
- Desktop: select Gnome.
- Packages: leave defaults and click Next.
- Partitions: choose Erase disk; for Swap select `Swap (no Hibernate)`.
- Users: for a machine named Ziggy, fill in:
  - What is your name? `Ziggy`
  - What name do you want to use to login? `teknolab`
  - What is the name of this computer? `ziggy`
  - Enter a secure password, tick “log in automatically without asking for the password”, and tick “use the same password for the administrator account”.
- Summary/Install: review and start the installation; reboot when finished and remove the USB.

## Post-installation setup

- Open a terminal
- `git clone https://github.com/skela/mdm .mdm`
- `cd .mdm`
- `make`

## Quick start

If you've previously run `make`, you should be able to run the `teknolab` command whenever you open a terminal. However if it fails, just run `source ~/.bashrc` and your shell should update. With `teknolab` you can either do a full update `teknolab update` or install needed packages with `teknolab install`.

## TeknoLab commands

These commands can be entered into ghostty or any other terminal emulator once the machine has been successfully setup.

`teknolab` - Help information about available commands.
`teknolab -i` or `teknolab --install` - Installs all needed packages.
`teknolab -r` or `teknolab --restore` - Sets up various configurations that are needed for TeknoLab lessons.
`teknolab -u` or `teknolab --update` - Does a quick update, which updates only what's necessary.
`teknolab -U` or `teknolab --upgrade` - Does a full upgrade of all installed packages, this may be needed should a package fail to install.
`teknolab check` - Checks required packages and, if present, compares versions with `packages.lock.json`; it does not change the machine.
`teknolab lock` - Captures installed system package versions and Flatpak commits into `packages.lock.json`. Run this on a tested, known-good machine, review the resulting file, then commit it to approve that baseline.
`make snapshot` - On the approved Arch machine, bundle the exact package files from the pacman/yay cache and the locked Flatpak commits into `dist/teknolab-baseline.tar.gz`.
`make publish-snapshot TAG=baseline-YYYYMMDD` - Upload that bundle to a GitHub Release (requires `gh` authenticated for this repository). Large bundles are split into numbered release assets; concatenate them in order to reassemble the archive.
`make deploy-snapshot TAG=baseline-YYYYMMDD` - Download, reassemble, and verify a release, then print an install plan without changing the machine.
`make deploy-snapshot TAG=baseline-YYYYMMDD APPLY=1` - Apply the verified baseline. This can downgrade packages and requires `sudo`.

## Software baseline

`packages.json` is the version-controlled list of software required on TeknoLab computers. `packages.lock.json` records the versions/Flatpak commits observed on an approved machine so other computers can be checked for drift. The lock is currently a comparison record only: installs still follow configured repositories, so exact version deployment and rollback require a controlled package source or snapshots.

### Retaining package artifacts

After approving and committing `packages.lock.json`, run `make snapshot` on that same machine from an interactive terminal. The system-wide Flatpak export invokes `sudo` and may prompt for authorization. Capture fails rather than silently publishing an incomplete baseline if a locked package version or required cached Arch package archive is missing. The resulting archive includes hashes for the retained artifacts and Flatpak USB bundle export. Inspect the archive, then publish it with a unique release tag, for example `make publish-snapshot TAG=baseline-2026-12-13`.

Deployment downloads and verifies all artifact hashes before showing a plan. Applying installs the archived Arch packages and deploys the recorded Flatpak commits from the retained sideload repository; it can downgrade software and should first be tested on a non-production computer. Arch dependency versions are still resolved by that machine's configured repositories, so this is not yet a fully frozen OS image. A GitHub Release is public if the repository is public, and release uploads are subject to GitHub's per-file size limits.
