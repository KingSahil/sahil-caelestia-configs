#!/usr/bin/env bash
set -euo pipefail

echo "==> Installing freshly built libcava, qt6-m3shapes-git, and quickshell-git..."
sudo pacman -U --noconfirm \
    /home/sahil/.cache/paru/clone/libcava/libcava-*.pkg.tar.zst \
    /home/sahil/.cache/paru/clone/qt6-m3shapes-git/qt6-m3shapes-git-*.pkg.tar.zst \
    /home/sahil/.cache/paru/clone/quickshell-git/quickshell-git-*.pkg.tar.zst

echo "==> Rebuilding and installing caelestia-shell against updated libraries..."
(
    cd /home/sahil/.cache/paru/clone/caelestia-shell
    makepkg -f --noconfirm
    sudo pacman -U --noconfirm /home/sahil/.cache/paru/clone/caelestia-shell/caelestia-shell-*.pkg.tar.zst
)

echo "==> Installing permanent pacman hook & health check..."
sudo bash /home/sahil/.local/share/caelestia-rebuild/install-system-hooks.sh

echo "==> Verifying health..."
/home/sahil/.local/bin/caelestia-health-check --check

echo "==> Starting caelestia shell -d..."
systemctl --user reset-failed caelestia-recovered-shell.service 2>/dev/null || true
caelestia shell -r -d || caelestia shell -d
