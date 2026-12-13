"""Open an interactive scrcpy session from a paired device's overview."""

from __future__ import annotations

import asyncio
import ipaddress
import json
import os
import re
import shutil
import subprocess
import time
from functools import lru_cache
from pathlib import Path

from gi.repository import Adw, Gio, GLib, Gtk

from ..config import CONFIG_DIR, RUNTIME_DIR, read_json, write_json_atomic
from ..i18n import _
from .orientation import OrientationCompanion


def _adb_devices(adb: str, target: str, usb_serial: str) -> tuple[list[tuple[str, str]], set[str]]:
    # Paired phones can advertise a new wireless port after reconnecting.
    # Only try TLS-connect advertisements; pairing advertisements are not devices.
    endpoints = set()
    wireless_serials = set()
    service = "_adb-tls-connect._tcp"

    def matches(name: str, host: str) -> bool:
        if usb_serial:
            return name.startswith(f"adb-{usb_serial}-")
        return bool(target and host == target)

    def connect_discovered() -> tuple[list[tuple[str, str]], bool]:
        for endpoint in sorted(endpoints):
            if endpoint in attempted:
                continue
            attempted.add(endpoint)
            try:
                subprocess.run(
                    [adb, "connect", endpoint], capture_output=True, text=True,
                    errors="replace", timeout=3,
                )
            except (OSError, subprocess.SubprocessError):
                continue
        for attempt in range(3 if endpoints else 1):
            if attempt:
                time.sleep(0.5)
            result = subprocess.run(
                [adb, "devices"], capture_output=True, text=True, errors="replace", check=True, timeout=5,
            )
            devices = []
            for line in result.stdout.splitlines():
                serial, separator, status = line.partition("\t")
                if serial and separator:
                    devices.append((serial, status.strip()))
            if any(status == "device" and (serial in endpoints or serial.rstrip(".") in wireless_serials)
                   for serial, status in devices):
                return devices, True
        return devices, False

    attempted: set[str] = set()
    try:
        discovered = subprocess.run(
            [adb, "mdns", "services"], capture_output=True, text=True,
            errors="replace", check=True, timeout=5,
        )
        for line in discovered.stdout.splitlines():
            # Instance names may contain spaces, e.g. an mDNS collision suffix "(2)".
            fields = line.rsplit(None, 2)
            if len(fields) != 3 or fields[1].rstrip(".") != service:
                continue
            name, _, endpoint = fields
            host, _, endpoint_port = endpoint.rpartition(":")
            if matches(name, host.strip("[]")) and endpoint_port.isdecimal():
                endpoints.add(endpoint)
                wireless_serials.add(f"{name}.{service}")
    except (OSError, subprocess.SubprocessError):
        pass
    devices, connected = connect_discovered()
    if not connected and shutil.which("avahi-browse"):
        try:
            discovered = subprocess.run(
                ["avahi-browse", "--resolve", "--terminate", "--parsable", service],
                capture_output=True, text=True, errors="replace", check=True, timeout=5,
            )
            for line in discovered.stdout.splitlines():
                fields = line.split(";", 9)
                if (len(fields) >= 9 and fields[0] == "="
                    and matches(fields[3], fields[7]) and fields[8].isdecimal()):
                    address = fields[7]
                    host = f"[{address}]" if ":" in address else address
                    endpoints.add(f"{host}:{fields[8]}")
                    wireless_serials.add(f"{fields[3]}.{service}")
        except (OSError, subprocess.SubprocessError):
            pass
        if endpoints - attempted:
            devices, _ = connect_discovered()
    return devices, wireless_serials | endpoints


@lru_cache(maxsize=16)
def _camera_sensor(adb: str, serial: str, facing: str) -> int:
    front = facing == "front"
    default = 270 if front else 90
    try:
        result = subprocess.run(
            [adb, "-s", serial, "shell", "dumpsys", "media.camera"],
            capture_output=True, text=True, errors="replace", check=True, timeout=4,
        )
        for block in result.stdout.split("== Camera HAL device "):
            lens = re.search(r"android\.lens\.facing[^\n]*\n\s*\[(FRONT|BACK|[01])\s*\]", block)
            angle = re.search(r"android\.sensor\.orientation[^\n]*\n\s*\[(0|90|180|270)\s*\]", block)
            if lens and angle and (lens[1] in ("FRONT", "0")) == front:
                return int(angle[1])
    except (OSError, subprocess.SubprocessError):
        pass
    return default


_last_device_rotation: dict[str, int] = {}


def _camera_rotation(adb: str, serial: str, facing: str) -> int:
    sensor = _camera_sensor(adb, serial, facing)
    device = _last_device_rotation.get(serial, 0)
    try:
        result = subprocess.run(
            [adb, "-s", serial, "shell", "dumpsys", "window", "displays"],
            capture_output=True, text=True, errors="replace", check=True, timeout=4,
        )
        proposed = re.search(r"mProposedRotation=ROTATION_(0|90|180|270)\b", result.stdout)
        current = re.search(r"\bmRotation=([0-3])\b", result.stdout)
        if proposed:
            device = int(proposed[1])
            _last_device_rotation[serial] = device
        elif current:
            device = int(current[1]) * 90
            _last_device_rotation[serial] = device
    except (OSError, subprocess.SubprocessError):
        pass
    return (-device - sensor if facing == "front" else sensor - device) % 360


def _rotation_offset() -> int:
    settings = read_json(CONFIG_DIR / "webcam-rotation.json", {})
    value = settings.get("angle", 0) if isinstance(settings, dict) else 0
    return value if value in (0, 90, 180, 270) else 0


def adb_transport(adb: str, address: str, device_id: str = "") -> str | None:
    """Prefer the selected phone on USB, then look for its wireless transport."""
    mappings = read_json(CONFIG_DIR / "camera-devices.json", {})
    usb_serial = mappings.get(device_id, "") if isinstance(mappings, dict) else ""
    if not isinstance(usb_serial, str) or not re.fullmatch(r"[A-Za-z0-9]{4,}", usb_serial):
        usb_serial = ""
    if usb_serial:
        result = subprocess.run(
            [adb, "devices"], capture_output=True, text=True,
            errors="replace", check=True, timeout=5,
        )
        if f"{usb_serial}\tdevice" in result.stdout.splitlines():
            return usb_serial
    if not address and not usb_serial:
        return None
    try:
        target = ipaddress.ip_address(address)
    except ValueError:
        target = None

    devices, wireless_serials = _adb_devices(adb, str(target) if target else "", usb_serial)
    for serial, status in devices:
        if status != "device":
            continue
        if serial.rstrip(".") in wireless_serials:
            return serial
        # Android includes the hardware serial in its wireless ADB instance name.
        if usb_serial and (
            serial == usb_serial
            or (serial.startswith(f"adb-{usb_serial}-") and serial.rstrip(".").endswith("._adb-tls-connect._tcp"))
        ):
            return serial
        if target is None:
            continue
        host, separator, serial_port = serial.rpartition(":")
        if separator and serial_port.isdecimal() and host.strip("[]") == str(target):
            return serial
        try:
            result = subprocess.run(
                [adb, "-s", serial, "shell", "ip", "-o", "addr", "show"],
                capture_output=True, text=True, check=True, timeout=4,
            )
        except (OSError, subprocess.SubprocessError):
            continue
        for cidr in re.findall(r"\binet6?\s+(\S+)", result.stdout):
            try:
                if ipaddress.ip_interface(cidr).ip == target:
                    return serial
            except ValueError:
                continue
    return None


def _wireless_port(value: str) -> int:
    value = value.strip()
    if not re.fullmatch(r"[0-9]{1,5}", value) or not 1 <= int(value) <= 65535:
        raise ValueError("Invalid ADB port")
    return int(value)


def _connect_wireless(
    adb: str, address: ipaddress.IPv4Address | ipaddress.IPv6Address,
    port: int, pairing_port: int | None, code: str,
) -> str | None:
    host = f"[{address}]" if address.version == 6 else str(address)
    if pairing_port is not None:
        result = subprocess.run(
            [adb, "pair", f"{host}:{pairing_port}"], input=code + "\n",
            capture_output=True, text=True, timeout=12,
        )
        if result.returncode or "Successfully paired" not in result.stdout:
            return None
    serial = f"{host}:{port}"
    subprocess.run([adb, "connect", serial], capture_output=True, timeout=6)
    result = subprocess.run(
        [adb, "-s", serial, "get-state"], capture_output=True, text=True, timeout=5,
    )
    return serial if result.returncode == 0 and result.stdout.strip() == "device" else None


def _remember_wireless_phone(adb: str, serial: str, device_id: str) -> None:
    result = subprocess.run(
        [adb, "-s", serial, "shell", "getprop", "ro.serialno"],
        capture_output=True, text=True, check=True, timeout=4,
    )
    hardware_serial = result.stdout.strip()
    if not re.fullmatch(r"[A-Za-z0-9]{4,}", hardware_serial):
        return
    path = CONFIG_DIR / "camera-devices.json"
    mappings = read_json(path, {})
    if not isinstance(mappings, dict):
        mappings = {}
    if mappings.get(device_id) != hardware_serial:
        mappings[device_id] = hardware_serial
        write_json_atomic(path, mappings)


def _shared_webcam() -> str | None:
    for name in Path("/sys/class/video4linux").glob("video*/name"):
        try:
            if name.read_text().strip() == "Caelestia Phone Camera":
                return f"/dev/{name.parent.name}"
        except OSError:
            continue
    return None


def _shared_preview_command(player: str, device: str) -> list[str]:
    gst = shutil.which("gst-launch-1.0")
    if gst:
        try:
            dump = subprocess.run(["pw-dump"], capture_output=True, check=True, timeout=2)
            for entry in json.loads(dump.stdout):
                props = entry.get("info", {}).get("props", {})
                if props.get("api.v4l2.path") == device and props.get("media.class") == "Video/Source":
                    return [
                        gst, "-q", "pipewiresrc", f'target-object={props["object.serial"]}',
                        "!", "queue", "leaky=downstream", "max-size-buffers=2",
                        "!", "videoconvert", "!", "autovideosink", "sync=false",
                    ]
        except (OSError, ValueError, subprocess.SubprocessError):
            pass
    return [
        player, "-hide_banner", "-loglevel", "warning",
        "-fflags", "nobuffer", "-probesize", "32", "-analyzeduration", "0",
        "-framedrop", "-noinfbuf", "-an", "-window_title", _("Caelestia Phone Camera"),
        "-f", "v4l2", "-i", device,
    ]


def show_mirroring(app, window, device: dict, camera: bool = False) -> None:
    adb = shutil.which("adb")
    scrcpy = shutil.which("scrcpy")
    dialog = Adw.AlertDialog(heading=_("Phone camera") if camera else _("Mirror screen"))
    dialog.add_response("cancel", _("Close"))
    dialog.set_close_response("cancel")

    if not adb or not scrcpy:
        dialog.set_body(_("Install scrcpy and Android platform tools (adb) to mirror your phone."))
        dialog.present(window)
        return

    dialog.set_body(_("Looking for Android devices…"))
    dialog.present(window)
    closed = False

    def on_closed(_dialog) -> None:
        nonlocal closed
        closed = True

    dialog.connect("closed", on_closed)

    def manual_connection(address: str) -> None:
        dialog.set_body(
            _("Enter the IP address and port shown on the Wireless debugging screen. "
              "If this PC needs pairing again, also enter the port and code from "
              "Pair device with pairing code.")
        )
        group = Adw.PreferencesGroup()
        host = Adw.EntryRow(title=_("Phone IP address"))
        host.set_text(address or "")
        connection = Adw.EntryRow(title=_("Connection port"))
        pairing = Adw.EntryRow(title=_("Pairing port (optional)"))
        code = Adw.PasswordEntryRow(title=_("Six-digit pairing code (optional)"))
        for row in (host, connection, pairing, code):
            group.add(row)
        button = Gtk.Button(label=_("Connect"))
        button.set_margin_top(8)
        group.add(button)
        dialog.set_extra_child(group)

        async def connect() -> None:
            button.set_sensitive(False)
            try:
                ip = ipaddress.ip_address(host.get_text().strip().strip("[]"))
                port = _wireless_port(connection.get_text())
                pairing_port = pairing.get_text().strip()
                pairing_code = code.get_text().strip()
                if pairing_port or pairing_code:
                    pair_port = _wireless_port(pairing_port)
                    if pair_port == port or not re.fullmatch(r"[0-9]{6}", pairing_code):
                        raise ValueError
                else:
                    pair_port = None
            except ValueError:
                dialog.set_body(_("Enter a valid IP address and connection port. To pair, use a "
                                  "different pairing port and a six-digit code."))
                button.set_sensitive(True)
                return
            try:
                serial = await asyncio.to_thread(_connect_wireless, adb, ip, port, pair_port, pairing_code)
            except (OSError, subprocess.SubprocessError):
                serial = None
            if closed:
                return
            if serial:
                code.set_text("")
                try:
                    await asyncio.to_thread(_remember_wireless_phone, adb, serial, device["id"])
                except (OSError, subprocess.SubprocessError):
                    app.toast(_("Connected. Could not save this phone for automatic reconnection."))
                if not closed:
                    ready(serial)
            else:
                dialog.set_body(_("ADB could not authorize the phone. Check the connection port, "
                                  "and open a fresh pairing dialog if the code has expired."))
                button.set_sensitive(True)

        button.connect("clicked", lambda *_: app.spawn(connect()))

    async def discover() -> None:
        selected = app.device(device["id"]) or device
        address = selected.get("address", "") if selected.get("reachable", True) else ""
        try:
            serial = await asyncio.to_thread(adb_transport, adb, address, selected["id"])
        except (OSError, subprocess.SubprocessError):
            serial = None
        if closed:
            return
        if serial:
            ready(serial)
        else:
            manual_connection(address)

    def ready(serial: str) -> None:
        dialog.set_extra_child(None)
        dialog.set_body(device["name"])
        group = Adw.PreferencesGroup()
        if camera:
            facing = Adw.ComboRow(title=_("Camera"), model=Gtk.StringList.new([_("Front"), _("Back")]))
            preferences = read_json(CONFIG_DIR / "camera-preview.json", {})
            if isinstance(preferences, dict) and preferences.get("facing") == "back":
                facing.set_selected(1)
            def remember_facing(row, _pspec):
                lens = "front" if row.get_selected() == 0 else "back"
                try:
                    write_json_atomic(CONFIG_DIR / "camera-preview.json", {"facing": lens})
                except OSError:
                    app.toast(_("Could not save the camera selection."))

            facing.connect("notify::selected", remember_facing)
            group.add(facing)
        if camera:
            dialog.set_extra_child(group)
        dialog.add_response("start", _("Start camera") if camera else _("Start mirroring"))
        dialog.set_response_appearance("start", Adw.ResponseAppearance.SUGGESTED)
        dialog.set_default_response("start")

        async def launch(serial: str, lens: str | None) -> None:
            if lens is None:
                try:
                    launcher = Gio.SubprocessLauncher.new(Gio.SubprocessFlags.NONE)
                    launcher.setenv("ADB", adb, True)
                    process = launcher.spawnv([scrcpy, "--serial", serial])
                except GLib.Error:
                    app.toast(_("Could not start scrcpy."))
                    return

                def finished(proc, result) -> None:
                    try:
                        proc.wait_check_finish(result)
                    except GLib.Error:
                        app.toast(_("Screen mirroring failed. Check the Android debugging connection and try again."))

                process.wait_check_async(None, finished)
                return

            webcam = _shared_webcam()
            player = shutil.which("ffplay")
            if webcam and player:
                try:
                    service = await asyncio.create_subprocess_exec(
                        "systemctl", "--user", "is-active", "--quiet", "caelestia-phone-webcam",
                    )
                    if await service.wait() == 0:
                        command = await asyncio.to_thread(_shared_preview_command, player, webcam)
                        process = await asyncio.create_subprocess_exec(*command)
                        try:
                            if await process.wait():
                                app.toast(_("Could not play the shared phone camera feed."))
                        finally:
                            if process.returncode is None:
                                process.terminate()
                                await process.wait()
                        return
                except OSError:
                    app.toast(_("Could not open the shared phone camera feed."))
                    return

            preview_marker = RUNTIME_DIR / "camera-preview.json"
            try:
                write_json_atomic(preview_marker, {"pid": os.getpid()})
            except OSError:
                app.toast(_("Could not reserve the phone camera."))
                return
            companion = OrientationCompanion(adb, serial)
            try:
                # Give the webcam service time to release the phone camera.
                await asyncio.sleep(2)
                if await companion.start():
                    for _attempt in range(10):
                        if companion.rotation is not None:
                            break
                        await asyncio.sleep(0.1)
                base_angle = await asyncio.to_thread(_camera_rotation, adb, serial, lens)
                if companion.rotation is not None:
                    sensor = await asyncio.to_thread(_camera_sensor, adb, serial, lens)
                    base_angle = (-companion.rotation - sensor if lens == "front"
                                  else sensor - companion.rotation) % 360
                direction = -1 if lens == "back" else 1
                angle = (direction * (base_angle + _rotation_offset())) % 360
                flip = "flip" if lens == "back" else ""
                try:
                    process = await asyncio.create_subprocess_exec(
                        scrcpy, "--serial", serial, "--video-source=camera", "--no-audio",
                        "--max-size=1280", f"--camera-facing={lens}", f"--display-orientation={flip}{angle}",
                        "--shortcut-mod=lalt",
                    )
                except OSError:
                    app.toast(_("Could not start scrcpy."))
                    return
                waiter = asyncio.create_task(process.wait())
                try:
                    next_sensor_check = 0.0
                    while True:
                        done, pending = await asyncio.wait({waiter}, timeout=0.2)
                        if done:
                            if waiter.result():
                                app.toast(_("Phone camera failed. Check that the phone camera is available."))
                            return
                        now = asyncio.get_running_loop().time()
                        if companion.rotation is not None:
                            sensor = await asyncio.to_thread(_camera_sensor, adb, serial, lens)
                            base_angle = (-companion.rotation - sensor if lens == "front"
                                          else sensor - companion.rotation) % 360
                        elif now >= next_sensor_check:
                            base_angle = await asyncio.to_thread(_camera_rotation, adb, serial, lens)
                            next_sensor_check = now + 1.0
                        new_angle = (direction * (base_angle + _rotation_offset())) % 360
                        turns = ((new_angle - angle) % 360) // 90
                        step = -1 if turns == 3 else 1
                        key = "Right" if step > 0 else "Left"
                        for _turn in range(1 if turns == 3 else turns):
                            try:
                                dispatch = await asyncio.create_subprocess_exec(
                                    "hyprctl", "dispatch",
                                    f'hl.dsp.send_shortcut({{mods="ALT", key="{key}", window="pid:{process.pid}"}})',
                                    stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
                                )
                                output, error = await dispatch.communicate()
                            except OSError:
                                break
                            if dispatch.returncode or output.strip() != b"ok":
                                break
                            angle = (angle + step * 90) % 360
                finally:
                    if process.returncode is None:
                        process.terminate()
                        await process.wait()
            finally:
                await companion.close()
                preview_marker.unlink(missing_ok=True)

        def start(_dialog, response) -> None:
            if response != "start":
                return
            lens = ("front" if facing.get_selected() == 0 else "back") if camera else None
            app.spawn(launch(serial, lens))

        dialog.connect("response", start)

    app.spawn(discover())
