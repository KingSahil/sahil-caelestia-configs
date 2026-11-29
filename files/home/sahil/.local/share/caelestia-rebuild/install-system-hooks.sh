#!/usr/bin/env bash
set -euo pipefail

install -Dm755 /home/sahil/.local/bin/caelestia-health-check /usr/local/bin/caelestia-health-check
install -Dm644 /home/sahil/.local/share/caelestia-rebuild/99-caelestia-rebuild.hook /etc/pacman.d/hooks/99-caelestia-rebuild.hook
echo "Installed /usr/local/bin/caelestia-health-check and /etc/pacman.d/hooks/99-caelestia-rebuild.hook"
