# Sahil Caelestia Configs

Snapshot updated 16 December 2026. Files under `files/` mirror their
original paths. See [RESTORE.md](RESTORE.md) before copying settings back.
The package lists record the installed versions.

This work-in-progress snapshot includes the current Hyprland bindings and
Quickshell changes to the bar, workspaces, notch, power menu, and dashboard.
The dashboard's equalizer uses EasyEffects. Its output preset is included.

Caelestia Connect forwards WhatsApp notifications with a **Show** action.
ZapFast opens the chat when the notification contains an international number
or the name matches a single international number in synced phone contacts.
The included desktop entries and notification handler expect the ZapFast
launcher at `~/.local/bin/zapfast`. Install ZapFast and link your WhatsApp
account separately.

Personal notes and the generated wallpaper thumbnail are kept out of the Git
snapshot. Some settings, paths, and symlinks are specific to this machine.

The public snapshot excludes local application history, runtime state,
machine-specific mount and phone settings, and locally installed CLI binaries.

The [WayScriber setup](patches/wayscriber/README.md) includes Gaomon S620
bindings, scribble-to-erase, rotation and screenshot selection.
