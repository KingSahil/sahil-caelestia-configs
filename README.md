# Sahil Caelestia Configs

Snapshot updated 29 November 2026. Files under `files/` mirror their
original paths. See [RESTORE.md](RESTORE.md) before copying settings back.
The package lists record the installed versions.

The Hyprland overrides in `files/home/sahil/.config/caelestia/hypr-user.lua`
use Alt + Tab to toggle between the two most recently focused normal or special workspaces.
Windows + Tab cycles windows, and Windows + Shift + Tab cycles in reverse.
They also add KDE-style smooth cursor zoom, Wayscriber screen annotation binds,
Hex dictation/capture binds, and automatic Hyprland ABI rebuild/loading for
`dynamic-cursors` via `caelestia-load-dynamic-cursors`.
The snapshot also includes `caelestia-safe-start`, `caelestia-health-check`,
`caelestia-rebuild`, `caelestia-recovered-shell.service`, the WhatsApp notification
`Show` action in Quickshell, Caelestia Connect, and `zinc` terminal defaults.

Personal notes and the generated wallpaper thumbnail are kept out of the Git
snapshot. Some settings, paths, and symlinks are specific to this machine.

The public snapshot excludes local application history, runtime state,
machine-specific mount and phone settings, and locally installed CLI binaries.
