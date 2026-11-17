
-- Fractional scaling: render supported apps natively; avoid stretching XWayland.
hl.monitor({ output = "eDP-1", mode = "2560x1600@240", position = "0x0", scale = 1.25 })
hl.config({ xwayland = { force_zero_scaling = true } })

-- Show/hide ZapFast without closing it.
hl.bind("SUPER + S", function()
    local target = "special:zapfast"
    local special = hl.get_active_special_workspace()
    if special and special.name == target then
        hl.dispatch(hl.dsp.workspace.toggle_special("zapfast"))
        return
    end

    local active = hl.get_active_workspace()
    local found = false
    local was_visible = false
    for _, window in ipairs(hl.get_windows() or {}) do
        if window.class and window.class:lower() == "zapfast" then
            found = true
            if active and window.workspace and window.workspace.name == active.name then
                was_visible = true
            end
            hl.dispatch(hl.dsp.window.move({ window = window, workspace = target, follow = false }))
        end
    end

    if not was_visible then
        hl.dispatch(hl.dsp.focus({ workspace = target }))
        if not found then
            hl.dispatch(hl.dsp.exec_cmd("zapfast", { workspace = target }))
        end
    end
end)

-- Load the tested build after startup. Skip retries after an interrupted load.
hl.on("hyprland.start", function()
    hl.exec_cmd([[
        {
            plugin="$HOME/.local/share/caelestia/plugins/dynamic-cursors-0.57.1.so"
            pending="$HOME/.config/caelestia/dynamic-cursors-load-pending"
            expected_abi="acc1aa0bfd4bd575dcb0f76c35ccf12b660a1ab9_aq_0.16_hu_0.14_hg_0.6_hc_0.1_hlg_0.6"
            if [ -e "$pending" ]; then
                echo "Skipped Dynamic Cursors: a previous load did not finish."
            elif [ -r "$plugin" ] && [ "$(hyprctl -j version | jq -r .abiHash)" = "$expected_abi" ]; then
                touch "$pending" || exit 1
                hyprctl plugin load "$plugin"
                if hyprctl plugin list | grep -q "Plugin dynamic-cursors" && hyprctl reload; then
                    rm -f "$pending"
                fi
            else
                echo "Skipped Dynamic Cursors: matching plugin or Hyprland ABI unavailable."
            fi
        } > "$HOME/.config/caelestia/dynamic-cursors-test.log" 2>&1
    ]])
end)
hl.env("HYPRCURSOR_THEME", require("variables").cursorTheme)
hl.env("HYPRCURSOR_SIZE", "24")
hl.config({ cursor = { enable_hyprcursor = true } })
if hl.plugin.dynamic_cursors then
    hl.config({ plugin = { dynamic_cursors = {
        enabled = true,
        mode = "tilt",
        shake = { enabled = true, base = 4.0, speed = 4.0, limit = 8.0, timeout = 2000 },
        hyprcursor = {
            enabled = true,
            nearest = 0,
            resolution = 384,
            fallback = "left_ptr",
        },
    } } })
end

-- Hypr-seam: load before configuring it so settings also work at login.
-- Optional native plugin: keep automatic loading disabled for login recovery.
if hl.plugin.seam then
    local vars = require("variables")
    hl.config({
        decoration = { rounding = 0 },
        plugin = { seam = {
            enabled = true,
            rounding = vars.windowRounding,
            rounding_power = vars.windowRoundingPower,
            seam_radius = 2,
            animate = true,
            animation_speed = 300,
            round_borders = true,
            round_shadows = true,
            -- Zen draws its content into a subsurface.
            force_round_risky_surfaces = true,
        } },
    })
end

-- Slower pointer speed for the external mouse.
hl.device({
    name = "yichip-2.4g-receiver-mouse",
    sensitivity = -0.5,
})

-- Reopen the apps saved by Caelestia's last power action.
hl.on("hyprland.start", function()
    hl.exec_cmd('"' .. os.getenv("HOME") .. '/.config/caelestia/session-restore.py" restore')
end)


-- Equibop can start directly in the tray without mapping a window.
hl.on("hyprland.start", function()
    hl.exec_cmd([[
        pgrep -u "$(id -u)" -f '^[^ ]*/electron[0-9]* ([-][^ ]* )*/usr/lib/equibop/app[.]asar( |$)' >/dev/null ||
            exec equibop --start-minimized
    ]])
end)

-- Show or hide windows that session restore parked as minimized.
hl.bind("SUPER + ALT + M", hl.dsp.workspace.toggle_special("minimized"))

-- Caelestia phone webcam rotation shortcuts
hl.bind("CTRL + ALT + Left", hl.dsp.exec_cmd("/home/sahil/.local/bin/caelestia-camera-rotate left"))
hl.bind("CTRL + ALT + Right", hl.dsp.exec_cmd("/home/sahil/.local/bin/caelestia-camera-rotate right"))

-- Keep a shared history for normal and special workspaces.
local current_workspace
local previous_workspace
local switching_workspace = false

local function remember_workspace(name)
    if not switching_workspace and name and name ~= "" and name ~= current_workspace then
        previous_workspace = current_workspace
        current_workspace = name
    end
end

local function active_workspace_name()
    local workspace = hl.get_active_special_workspace() or hl.get_active_workspace()
    return workspace and workspace.name
end

remember_workspace(active_workspace_name())
hl.on("workspace.active", function(workspace)
    if workspace and workspace.name then
        remember_workspace(workspace.name)
    end
end)
hl.on("workspace.special_active", function(workspace)
    if workspace and workspace.name then
        remember_workspace(workspace.name)
    else
        local normal = hl.get_active_workspace()
        remember_workspace(normal and normal.name)
    end
end)

hl.config({ binds = { allow_workspace_cycles = true } })
hl.bind("ALT + TAB", function()
    local target = previous_workspace
    if not target then
        hl.dispatch(hl.dsp.focus({ workspace = "previous" }))
        return
    end
    local origin = active_workspace_name()
    switching_workspace = true
    local special = hl.get_active_special_workspace()
    if special and not target:match("^special:") then
        hl.dispatch(hl.dsp.workspace.toggle_special((special.name:gsub("^special:", ""))))
    end
    hl.dispatch(hl.dsp.focus({ workspace = target }))
    switching_workspace = false
    current_workspace = active_workspace_name()
    if current_workspace == target then
        previous_workspace = origin
    end
end, { description = "Toggle previous workspace" })
