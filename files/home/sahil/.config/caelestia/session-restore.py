#!/usr/bin/python
"""Remember graphical apps before a Caelestia power action."""
import json
import os
from pathlib import Path
import re
import shlex
import subprocess
import sys
import tempfile
import time

from gi.repository import Gio


state_dir = Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local/state") / "caelestia"
snapshot = state_dir / "session-apps.json"
power_actions = {
    "shutdown": ["systemctl", "poweroff"],
    "reboot": ["systemctl", "reboot"],
    "logout": ["hyprctl", "dispatch", "hl.dsp.exit()"],
}


def windows():
    clients = json.loads(subprocess.check_output(["hyprctl", "clients", "-j"]))
    return [client for client in clients if client["mapped"]]


def app_index():
    aliases = {}
    app_ids = set()
    for app in Gio.AppInfo.get_all():
        app_id = app.get_id()
        if not app_id or not app.should_show() or app.get_boolean("Terminal"):
            continue
        app_ids.add(app_id)
        for name in (app_id.removesuffix(".desktop"), app.get_startup_wm_class()):
            if name:
                aliases[name.casefold()] = app_id
    if "dev.zed.Zed.desktop" in app_ids:
        aliases["zeditor"] = "dev.zed.Zed.desktop"
    return aliases, app_ids


def app_for_window(client, aliases):
    for key in ("initialClass", "class"):
        app_id = aliases.get(client[key].casefold())
        if app_id:
            return app_id
    return None


def workspace_for_window(client):
    workspace = client["workspace"]
    if workspace["type"] == "special":
        return workspace["name"]
    if client.get("minimized") or client.get("hidden"):
        return "special:minimized"
    if workspace["type"] == "normal":
        return str(workspace["id"]) if workspace["id"] > 0 else "name:" + workspace["name"]
    return None


def save():
    aliases, _ = app_index()
    apps = {}
    for client in windows():
        app_id = app_for_window(client, aliases)
        target = workspace_for_window(client)
        if not app_id or app_id == "equibop.desktop" or not target:
            continue
        previous = apps.get(app_id)
        # Restore one window per app, preferring a visible regular workspace.
        if previous is None or (
            previous["workspace"].startswith("special:") and not target.startswith("special:")
        ):
            apps[app_id] = {
                "workspace": target,
                "class": client["initialClass"] or client["class"],
            }

    state_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", dir=state_dir, delete=False) as temp:
        temp_path = Path(temp.name)
        try:
            json.dump(apps, temp, indent=2)
            temp.write("\n")
            temp.flush()
            os.fsync(temp.fileno())
            temp_path.replace(snapshot)
        finally:
            temp_path.unlink(missing_ok=True)
    return apps


def dispatch(command):
    response = subprocess.check_output(["hyprctl", "dispatch", command], text=True)
    if response.strip() != "ok":
        raise RuntimeError(response.strip())


def restore():
    dispatch('hl.dsp.focus({ workspace = "1" })')
    if not snapshot.exists():
        return
    try:
        restore_apps()
    finally:
        dispatch('hl.dsp.focus({ workspace = "1" })')


def evaluate(code):
    response = subprocess.check_output(["hyprctl", "eval", code], text=True)
    if response.strip() != "ok":
        raise RuntimeError(response.strip())


def restore_apps():
    aliases, installed = app_index()
    running = {app_for_window(client, aliases) for client in windows()}
    pending = {}
    rules = {}
    try:
        for app_id, entry in json.loads(snapshot.read_text()).items():
            if not entry or app_id == "equibop.desktop" or app_id not in installed:
                continue
            # Older snapshots stored the regular workspace as a string.
            workspace = entry if isinstance(entry, str) else entry["workspace"]
            special = workspace.startswith("special:")
            if special and isinstance(entry, str):
                continue
            target = json.dumps(workspace + " silent", ensure_ascii=False)
            if special and app_id not in running:
                # Match the window itself, even when gtk-launch hands off
                # to a process outside Hyprland's launch tracking.
                rule = f"caelestia_restore_rule_{len(rules)}"
                match = json.dumps(re.escape(entry["class"]), ensure_ascii=False)
                evaluate(
                    f'{rule} = hl.window_rule({{ name = "{rule}", '
                    f'match = {{ class = {match} }}, workspace = {target}, '
                    'no_initial_focus = true, suppress_event = "activate activatefocus" })'
                )
                rules[app_id] = rule
            pending[app_id] = workspace
            if app_id not in running:
                command = json.dumps(shlex.join(["gtk-launch", "--", app_id]))
                dispatch(f"hl.dsp.exec_cmd({command}, {{ workspace = {target} }})")

        # Correct placement if a launcher ignored its workspace hint.
        deadline = time.monotonic() + 20
        while pending and time.monotonic() < deadline:
            for client in windows():
                app_id = app_for_window(client, aliases)
                if app_id not in pending:
                    continue
                target = pending.pop(app_id)
                current = workspace_for_window(client)
                if target != current and (
                    app_id not in running
                    or target.startswith("special:")
                    or not (current or "").startswith("special:")
                ):
                    selector = json.dumps("address:" + client["address"])
                    workspace = json.dumps(target, ensure_ascii=False)
                    dispatch(f"hl.dsp.window.move({{ window = {selector}, workspace = {workspace}, follow = false }})")
            if pending:
                time.sleep(0.2)
        snapshot.unlink()
    finally:
        for rule in rules.values():
            evaluate(f"if {rule} then {rule}:set_enabled(false); {rule} = nil end")


def main(action):
    if action == "restore":
        restore()
    elif action == "preview":
        aliases, _ = app_index()
        print(json.dumps({client["class"]: app_for_window(client, aliases) for client in windows()}, indent=2))
    else:
        try:
            save()
        except (OSError, ValueError, subprocess.SubprocessError) as error:
            print(f"Could not save the Caelestia session: {error}", file=sys.stderr)
        subprocess.run(power_actions[action], check=True)


if __name__ == "__main__":
    main(sys.argv[1])
