
-- Fractional scaling: render supported apps natively; avoid stretching XWayland.
hl.monitor({ output = "eDP-1", mode = "2560x1600@240", position = "0x0", scale = 1.25 })
hl.config({ xwayland = { force_zero_scaling = true } })

-- Show/hide ZapFast without closing it.
hl.bind("SUPER + Z", function()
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
            hl.dispatch(hl.dsp.exec_cmd("/home/sahil/.local/bin/zapfast", { workspace = target }))
        end
    end
end)

-- Open files launched from the ZapFast scratchpad on the normal workspace beneath it.
hl.on("window.open", function(window)
    local special = hl.get_active_special_workspace()
    local normal = hl.get_active_workspace()
    if not special or special.name ~= "special:zapfast" or not normal
        or not window.workspace or window.workspace.name ~= special.name
        or not window.class or window.class:lower() == "zapfast" then
        return
    end

    hl.dispatch(hl.dsp.window.move({ window = window, workspace = normal, follow = false }))
    hl.dispatch(hl.dsp.workspace.toggle_special("zapfast"))
    hl.dispatch(hl.dsp.focus({ window = window }))
end)

-- Set the cursor theme before the plugin caches Hyprland's cursor state.
hl.on("hyprland.start", function()
    local vars = require("variables")
    hl.exec_cmd(string.format("hyprctl setcursor '%s' %d && /home/sahil/.local/bin/caelestia-load-dynamic-cursors", vars.cursorTheme, vars.cursorSize))
end)
hl.env("HYPRCURSOR_THEME", require("variables").cursorTheme)
hl.env("HYPRCURSOR_SIZE", "24")
hl.config({ cursor = { enable_hyprcursor = true } })
if hl.plugin.dynamic_cursors then
    hl.config({ plugin = { dynamic_cursors = {
        enabled = true,
        mode = "tilt",
        -- OpenTabletDriver in AbsoluteMode moves via cursor warps instead of relative deltas.
        ignore_warps = false,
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


-- Show or hide windows that session restore parked as minimized.
hl.bind("SUPER + ALT + M", hl.dsp.workspace.toggle_special("minimized"))

-- Caelestia phone webcam rotation shortcuts
hl.bind("CTRL + ALT + Left", hl.dsp.exec_cmd("/home/sahil/.local/bin/caelestia-camera-rotate left"))
hl.bind("CTRL + ALT + Right", hl.dsp.exec_cmd("/home/sahil/.local/bin/caelestia-camera-rotate right"))

-- Toggle between the two most recently focused normal workspaces.
hl.config({ binds = { allow_workspace_cycles = true } })
hl.bind("ALT + TAB", hl.dsp.focus({ workspace = "previous" }), { description = "Toggle previous workspace" })

-- Hex hold-to-talk dictation.
hl.bind("ALT + Space", hl.dsp.global("anomaly.hex:dictation"))

-- Hex Annotate.
hl.bind("F9", hl.dsp.global("anomaly.hex:capture"))

-- KDE-style smooth cursor zoom (default: edge-push; Super + Alt + Z toggles continuous follow).
hl.config({ cursor = { zoom_rigid = false, zoom_detached_camera = true } })
hl.animation({ leaf = "zoomFactor", enabled = true, speed = 3, bezier = "emphasizedDecel" })

local function scale_zoom(factor)
    local cur = hl.get_config("cursor.zoom_factor") or 1.0
    local next_val = cur * factor
    if next_val < 1.05 then
        next_val = 1.0
    elseif next_val > 10.0 then
        next_val = 10.0
    end
    hl.config({ cursor = { zoom_factor = next_val } })
end

local function toggle_default_zoom()
    local cur = hl.get_config("cursor.zoom_factor") or 1.0
    hl.config({ cursor = { zoom_factor = (cur > 1.05) and 1.0 or 2.0 } })
end

hl.bind("CTRL + SHIFT + SUPER + Equal", function() scale_zoom(1.25) end, { repeating = true, description = "Zoom in" })
hl.bind("CTRL + SHIFT + SUPER + Minus", function() scale_zoom(0.8) end, { repeating = true, description = "Zoom out" })
hl.bind("CTRL + 1", toggle_default_zoom, { description = "Toggle ZoomIt default zoom (2x)" })
hl.bind("SUPER + SHIFT + Z", toggle_default_zoom, { description = "Toggle default zoom (2x)" })
hl.bind("SUPER + BackSpace", function()
    hl.config({ cursor = { zoom_factor = 1.0 } })
end, { description = "Reset zoom" })

hl.bind("SUPER + SHIFT + mouse_up", function() scale_zoom(1.25) end, { description = "Zoom in" })
hl.bind("SUPER + SHIFT + mouse_down", function() scale_zoom(0.8) end, { description = "Zoom out" })
hl.bind("SUPER + SHIFT + mouse:274", function()
    hl.config({ cursor = { zoom_factor = 1.0 } })
end, { description = "Reset zoom" })

hl.bind("SUPER + ALT + Z", function()
    local detached = not hl.get_config("cursor.zoom_detached_camera")
    hl.config({ cursor = { zoom_rigid = false, zoom_detached_camera = detached } })
    local label = detached and "Edge-push (moves at edges)" or "Follow cursor (continuous)"
    hl.exec_cmd("notify-send -u low -t 1500 -a 'Zoom' -h string:x-canonical-private-synchronous:zoom-mode 'Zoom tracking' '" .. label .. "'")
end, { description = "Toggle zoom tracking mode" })

-- Live screen annotation (PowerToys/ZoomIt style, keeps drawings & settings; E to clear) with stylus pressure support.
hl.layer_rule({ match = { namespace = "wayscriber.*" }, no_anim = true })
hl.on("hyprland.start", function()
    hl.exec_cmd([[
        pgrep -u "$(id -u)" -x wayscriber >/dev/null ||
            exec /home/sahil/.local/bin/wayscriber --daemon --no-tray
    ]])
end)
hl.bind("CTRL + 2", hl.dsp.exec_cmd("/home/sahil/.local/bin/wayscriber --daemon-toggle"), { description = "Toggle screen draw overlay (ZoomIt)" })
hl.bind("SUPER + SHIFT + D", hl.dsp.exec_cmd("/home/sahil/.local/bin/wayscriber --daemon-toggle"), { description = "Toggle screen draw overlay" })
hl.bind("CTRL + 3", hl.dsp.exec_cmd("/home/sahil/.local/bin/wayscriber --light-toggle"), { description = "Toggle draw scroll/click passthrough" })
hl.bind("SUPER + ALT + D", hl.dsp.exec_cmd("/home/sahil/.local/bin/wayscriber --light-toggle"), { description = "Toggle draw scroll/click passthrough" })

-- Toggle power hub / session menu with Alt + F4.
hl.bind("ALT + F4", hl.dsp.exec_cmd("caelestia shell drawers toggle session"), { description = "Toggle power hub / session menu" })


-- Dismiss the visible drawing overlay before closing a focused window.
hl.unbind("SUPER + Q")
hl.bind("SUPER + Q", function()
    for _, layer in pairs(hl.get_layers()) do
        if layer.mapped and layer.namespace == "wayscriber" then
            hl.exec_cmd("/home/sahil/.local/bin/wayscriber --daemon-toggle")
            return
        end
    end
    hl.dispatch(hl.dsp.window.close())
end, { description = "Dismiss WayScriber or close the focused window" })

-- Dynamic cursors can be composited into a frozen screenshot before selection.
hl.unbind("SUPER + SHIFT + S")
hl.bind("SUPER + SHIFT + S", hl.dsp.exec_cmd("/home/sahil/.local/bin/caelestia-freeze-clean"), { description = "Freeze Caelestia screenshot without cursor" })
