"""Gracefully dismiss only an existing WayScriber drawing surface."""
import json
import os
from pathlib import Path
import signal
import subprocess


def dismiss(monitors):
    for monitor in monitors.values():
        for group in monitor.get("levels", {}).values():
            for layer in group:
                pid = layer.get("pid", 0)
                if layer.get("namespace") != "wayscriber" or pid <= 0:
                    continue
                fd = os.pidfd_open(pid)
                try:
                    proc = Path("/proc") / str(pid)
                    if (proc / "exe").samefile(Path.home() / ".local/bin/wayscriber") and (
                        b"--active" in (proc / "cmdline").read_bytes().split(b"\0")
                    ):
                        signal.pidfd_send_signal(fd, signal.SIGTERM)
                        return
                finally:
                    os.close(fd)


if __name__ == "__main__":
    try:
        dismiss(json.loads(subprocess.check_output(["hyprctl", "layers", "-j"], timeout=2)))
    except (ProcessLookupError, FileNotFoundError):
        pass  # Already dismissed.
