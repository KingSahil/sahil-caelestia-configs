#!/usr/bin/env bash
# Installs Caelestia Connect for the current user and integrates it with the Caelestia shell.
#   ./install.sh               install / update
#   ./install.sh --no-shell    do not touch the Caelestia shell
#   ./install.sh --uninstall   remove everything (keeps pairing data in ~/.config/caelestia-connect)
set -euo pipefail

SRC="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BIN="$HOME/.local/bin"
APPS="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
ICONS="${XDG_DATA_HOME:-$HOME/.local/share}/icons/hicolor/scalable/apps"
UNITS="${XDG_CONFIG_HOME:-$HOME/.config}/systemd/user"
NAUTILUS="${XDG_DATA_HOME:-$HOME/.local/share}/nautilus-python/extensions"
SHELL_DIR="${CAELESTIA_SHELL_DIR:-$HOME/.config/quickshell/caelestia}"
PY="$(command -v python3)"

shell=1
case "${1:-}" in
--uninstall)
    systemctl --user disable --now caelestia-connectd.service 2>/dev/null || true
    rm -f "$BIN/caelestia-connect" "$BIN/caelestia-connectd" "$BIN/caelestia-connect-cli" \
        "$APPS/org.caelestia.Connect.desktop" "$ICONS/org.caelestia.Connect.svg" \
        "$UNITS/caelestia-connectd.service" "$NAUTILUS/caelestia_connect_nautilus.py"
    [ -d "$SHELL_DIR" ] && "$PY" "$SRC/caelestia/integrate.py" --shell "$SHELL_DIR" --uninstall || true
    systemctl --user daemon-reload || true
    echo "Caelestia Connect removed."
    exit 0
    ;;
--no-shell) shell=0 ;;
esac

echo ":: Checking dependencies"
missing=()
"$PY" -c 'import gi; gi.require_version("Gtk","4.0"); gi.require_version("Adw","1")' 2>/dev/null || missing+=(libadwaita python-gobject)
command -v wl-copy >/dev/null || missing+=(wl-clipboard)
command -v pactl >/dev/null || missing+=(libpulse)
command -v sshfs >/dev/null || missing+=(sshfs)
if ((${#missing[@]})); then
    echo "   Optional/required packages missing: ${missing[*]}"
    echo "   Install with: sudo pacman -S --needed ${missing[*]}"
fi
if [ ! -w /dev/uinput ]; then
    echo "   /dev/uinput is not writable: controlling this PC from the phone will not work."
    echo "   Fix with: echo 'KERNEL==\"uinput\", GROUP=\"input\", MODE=\"0660\", TAG+=\"uaccess\"' | sudo tee /etc/udev/rules.d/60-uinput.rules"
fi

echo ":: Checking the Caelestia Connect Python environment"
VENV="$SRC/.venv"
VENV_PY="$VENV/bin/python3"
if [ ! -x "$VENV_PY" ]; then
    "$PY" -m venv --system-site-packages --without-pip "$VENV"
fi

check_local_dependencies() {
    "$VENV_PY" - <<'PYTHON'
import sysconfig
from pathlib import Path

import _cffi_backend
import cffi
import evdev
import pycparser
from cryptography.hazmat.bindings import _rust

site_packages = Path(sysconfig.get_path("platlib")).resolve()
for module in (cffi, _cffi_backend, pycparser, evdev, _rust):
    if not Path(module.__file__).resolve().is_relative_to(site_packages):
        raise SystemExit(f"{module.__name__} must be installed in {site_packages}")
PYTHON
}

if ! check_local_dependencies; then
    if command -v uv >/dev/null; then
        uv pip install --python "$VENV_PY" --reinstall cryptography cffi evdev
    else
        "$VENV_PY" -m pip --version >/dev/null 2>&1 || "$VENV_PY" -m ensurepip
        "$VENV_PY" -m pip install --ignore-installed cryptography cffi evdev
    fi
    check_local_dependencies
fi
"$VENV_PY" -c 'import gi; gi.require_version("Gtk", "4.0"); gi.require_version("Adw", "1")'

echo ":: Installing launchers into $BIN"
mkdir -p "$BIN" "$APPS" "$ICONS" "$UNITS" "$NAUTILUS"
for pair in "caelestia-connect:caelestia_connect.ui" "caelestia-connectd:caelestia_connect.daemon" \
    "caelestia-connect-cli:caelestia_connect.cli"; do
    name="${pair%%:*}" mod="${pair#*:}"
    cat >"$BIN/$name" <<EOF
#!/bin/sh
export PYTHONPATH="$SRC\${PYTHONPATH:+:\$PYTHONPATH}"
exec "$VENV_PY" -m $mod "\$@"
EOF
    chmod +x "$BIN/$name"
done

echo ":: Installing desktop entry, icon and Nautilus extension"
sed "s|@BIN@|$BIN|g" "$SRC/data/org.caelestia.Connect.desktop" >"$APPS/org.caelestia.Connect.desktop"
cp "$SRC/data/org.caelestia.Connect.svg" "$ICONS/"
cp "$SRC/data/nautilus/caelestia_connect_nautilus.py" "$NAUTILUS/"
command -v update-desktop-database >/dev/null && update-desktop-database "$APPS" 2>/dev/null || true
command -v gtk-update-icon-cache >/dev/null && gtk-update-icon-cache -q -t "${ICONS%/scalable/apps}" 2>/dev/null || true

echo ":: Installing and starting the user service"
sed "s|@BIN@|$BIN|g" "$SRC/data/caelestia-connectd.service" >"$UNITS/caelestia-connectd.service"
systemctl --user daemon-reload
systemctl --user enable caelestia-connectd.service >/dev/null
systemctl --user restart caelestia-connectd.service

if ((shell)) && [ -d "$SHELL_DIR" ]; then
    echo ":: Integrating with the Caelestia shell ($SHELL_DIR)"
    if "$PY" "$SRC/caelestia/integrate.py" --shell "$SHELL_DIR"; then
        echo "   Restart the shell to load it: qs -c caelestia kill; caelestia shell -d"
    fi
fi

if command -v ufw >/dev/null && [ -r /etc/ufw/user.rules ] && ! grep -q 1714 /etc/ufw/user.rules; then
    echo ":: ufw is active without KDE Connect ports. Open them with:"
    echo "   sudo ufw allow 1714:1764/udp && sudo ufw allow 1714:1764/tcp"
fi
echo "Done. Open \"Caelestia Connect\" from the launcher, or use the phone icon in the bar."
