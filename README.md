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
`teknolab check` - Checks that all packages in `packages.json` are installed; it does not change the machine.

## Software baseline

`packages.json` is the version-controlled list of software required on TeknoLab computers. Add or remove packages there, then use `teknolab install` to apply the baseline or `teknolab check` to detect missing packages. This first step checks package presence, not exact versions: system packages and Flatpaks still follow their configured repositories. Exact version matching and rollback require a controlled package source or snapshots.
