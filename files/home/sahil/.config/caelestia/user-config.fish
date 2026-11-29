# Auto-rebuild Caelestia/Quickshell AUR packages if a system update broke ABI/shared libs
function __caelestia_post_update_check
    if test -f /var/lib/caelestia-rebuild-needed
        or not /home/sahil/.local/bin/caelestia-health-check --check >/dev/null 2>&1
        echo ""
        echo "==> [caelestia] System update requires rebuilding Caelestia/Quickshell packages..."
        /home/sahil/.local/bin/caelestia-rebuild
    end
end

function paru --wraps paru
    command paru $argv
    set -l rc $status
    __caelestia_post_update_check
    return $rc
end

function pacman --wraps pacman
    command pacman $argv
    set -l rc $status
    __caelestia_post_update_check
    return $rc
end
