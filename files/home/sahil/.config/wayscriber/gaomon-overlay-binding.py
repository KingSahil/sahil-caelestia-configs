#!/usr/bin/env python3
"""Switch a Gaomon pen binding when Hyprland maps or unmaps WayScriber."""

import json
import os
from pathlib import Path
import signal
import socket
import subprocess
import tempfile
import threading
import time

TABLET = "Gaomon S620"
TOGGLE = {
    "Path": "OpenTabletDriver.Desktop.Binding.MultiKeyBinding",
    "Settings": [{"Property": "Keys", "Value": "F24"}],
    "Enable": True,
}
STOP = threading.Event()


def run(*args):
    return subprocess.run(args, check=True, capture_output=True, text=True, timeout=4).stdout


def pen_buttons(settings):
    profile = next(profile for profile in settings["Profiles"] if profile["Tablet"] == TABLET)
    return profile["Bindings"]["PenButtons"]


def overlay_visible():
    monitors = json.loads(run("hyprctl", "layers", "-j"))
    return any(
        layer.get("namespace") == "wayscriber"
        for monitor in monitors.values()
        for group in monitor.get("levels", {}).values()
        for layer in group
    )


class CursorShake:
    """Pause shake-to-find only for the lifetime of the drawing overlay."""

    def __init__(self):
        self.restore = False

    def sync(self, visible):
        if not visible and not self.restore:
            return
        try:
            if visible:
                option = json.loads(run("hyprctl", "getoption", "plugin:dynamic-cursors:shake:enabled", "-j"))
                if not option.get("bool"):
                    return
            value = "false" if visible else "true"
            command = "function() hl.config({plugin={dynamic_cursors={shake={enabled=%s}}}}) end" % value
            if run("hyprctl", "dispatch", command).strip() == "ok":
                self.restore = visible
        except (OSError, subprocess.SubprocessError, ValueError, AttributeError):
            # Missing plugin or compositor restart must not block pen bindings.
            return


def reconcile(snapshot_path, visible):
    settings_path = Path.home() / ".config/OpenTabletDriver/settings.json"
    scroll = pen_buttons(json.loads(settings_path.read_text()))[0]
    if scroll.get("Path") != "ScrollBinding.DragScrollBinding":
        raise ValueError("The saved first pen button is missing its scrolling binding")

    run("otd", "save", str(snapshot_path))
    settings = json.loads(snapshot_path.read_text())
    buttons = pen_buttons(settings)
    desired = TOGGLE if visible else scroll
    if buttons[0] != desired:
        if buttons[0].get("Path") != scroll["Path"] and buttons[0] != TOGGLE:
            raise ValueError("The first pen button has a different live binding")
        buttons[0] = desired
        snapshot_path.write_text(json.dumps(settings))
        run("otd", "load", str(snapshot_path))


def watch(snapshot_path, shake):
    event_socket = (
        Path(os.environ["XDG_RUNTIME_DIR"])
        / "hypr" / os.environ["HYPRLAND_INSTANCE_SIGNATURE"] / ".socket2.sock"
    )
    while not STOP.is_set():
        try:
            with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as connection:
                connection.settimeout(2.0)
                connection.connect(str(event_socket))
                last_sync = 0.0
                pending = b""
                while not STOP.is_set():
                    now = time.monotonic()
                    if now - last_sync >= 2.0:
                        visible = overlay_visible()
                        shake.sync(visible)
                        reconcile(snapshot_path, visible)
                        last_sync = now
                    try:
                        data = connection.recv(8192)
                    except TimeoutError:
                        continue
                    if not data:
                        break
                    *lines, pending = (pending + data).split(b"\n")
                    if any(line in (b"openlayer>>wayscriber", b"closelayer>>wayscriber") for line in lines):
                        last_sync = 0.0
        except (OSError, subprocess.SubprocessError, ValueError, KeyError, StopIteration) as error:
            print(f"Gaomon binding sync will retry: {error}", flush=True)
        STOP.wait(1.0)


def main():
    for signum in (signal.SIGINT, signal.SIGTERM):
        signal.signal(signum, lambda *_: STOP.set())

    with tempfile.TemporaryDirectory() as directory:
        snapshot_path = Path(directory) / "otd-settings.json"
        shake = CursorShake()
        try:
            watch(snapshot_path, shake)
        finally:
            shake.sync(False)
            reconcile(snapshot_path, False)


if __name__ == "__main__":
    main()
