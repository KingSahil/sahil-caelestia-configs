"""Publish a V4L2 webcam and open the phone camera only while it has a reader."""

from __future__ import annotations

import asyncio
import fcntl
import json
import os
import select
import signal
import struct
import subprocess
import sys
from contextlib import suppress
from pathlib import Path

from ..config import CONFIG_DIR, RUNTIME_DIR, read_json, write_json_atomic
from .mirroring import _camera_rotation, adb_transport

# Linux x86-64 V4L2 ABI and v4l2loopback's client usage event.
SUBSCRIBE_EVENT = 0x4020565A
DEQUEUE_EVENT = 0x80885659
CLIENT_USAGE = 0x10E00001
WIDTH, HEIGHT = 960, 1280
saved_rotation = read_json(CONFIG_DIR / "webcam-rotation.json", {})
rotation_offset = saved_rotation.get("angle", 0) if isinstance(saved_rotation, dict) else 0
if rotation_offset not in (0, 90, 180, 270):
    rotation_offset = 0


def selected_transport(device_id: str) -> str | None:
    state = subprocess.run(
        [sys.executable, "-m", "caelestia_connect.cli", "state"],
        capture_output=True, text=True, check=True, timeout=5,
    )
    selected = next(
        (phone for phone in json.loads(state.stdout)["devices"]
         if phone["id"] == device_id and phone["paired"]),
        None,
    )
    if selected is None:
        return None
    address = selected.get("address", "") if selected["reachable"] else ""
    return adb_transport("adb", address, selected["id"])


async def stop(process: asyncio.subprocess.Process) -> None:
    if process.returncode is None:
        with suppress(ProcessLookupError):
            process.terminate()
        try:
            await asyncio.wait_for(process.wait(), 3)
        except TimeoutError:
            with suppress(ProcessLookupError):
                process.kill()
            await process.wait()


def selected_camera() -> str:
    settings = read_json(CONFIG_DIR / "camera-preview.json", {})
    if isinstance(settings, dict) and settings.get("facing") == "back":
        return "back"
    return "front"


def preview_active() -> bool:
    marker = read_json(RUNTIME_DIR / "camera-preview.json", {})
    pid = marker.get("pid") if isinstance(marker, dict) else None
    if not isinstance(pid, int) or pid <= 0:
        return False
    try:
        command = (Path("/proc") / str(pid) / "cmdline").read_bytes().split(b"\0")
        return any(b"caelestia_connect.ui" in arg for arg in command)
    except OSError:
        return False


def webcam_filter(angle: int, facing: str) -> str:
    transforms = {0: [], 90: ["transpose=clock"], 180: ["hflip", "vflip"], 270: ["transpose=cclock"]}
    filters = transforms[angle]
    if facing == "back":
        filters.append("hflip")
    filters.extend((
        f"scale={WIDTH}:{HEIGHT}:force_original_aspect_ratio=decrease:force_divisible_by=2",
        f"pad={WIDTH}:{HEIGHT}:(ow-iw)/2:(oh-ih)/2",
        "setsar=1",
    ))
    return ",".join(filters)


async def capture(device_id: str, device: str) -> None:
    facing = selected_camera()
    transport = await asyncio.to_thread(selected_transport, device_id)
    if not transport:
        raise RuntimeError("Selected phone is unavailable over ADB")
    sensor_angle = await asyncio.to_thread(_camera_rotation, "adb", transport, facing)
    offset = rotation_offset
    angle = ((180 if 90 <= sensor_angle < 270 else 0) + offset - 90) % 360

    # Pass the encoded stream through an anonymous pipe, with no recording on disk.
    reader, writer = os.pipe()
    phone = converter = None
    try:
        try:
            converter = await asyncio.create_subprocess_exec(
                "ffmpeg", "-nostdin", "-loglevel", "error", "-probesize", "32",
                "-analyzeduration", "0", "-flags", "low_delay", "-threads", "2",
                "-filter_threads", "2", "-f", "matroska", "-i", "pipe:0", "-an",
                "-vf", webcam_filter(angle, facing), "-pix_fmt", "yuv420p",
                "-f", "v4l2", device, stdin=reader,
            )
            phone = await asyncio.create_subprocess_exec(
                "scrcpy", "--serial", transport, "--video-source=camera", f"--camera-facing={facing}",
                "--camera-ar=sensor", "--max-size=1280", "--no-audio", "--no-window",
                "--record-format=mkv", f"--record=/proc/self/fd/{writer}", pass_fds=(writer,),
            )
        finally:
            os.close(reader)
            os.close(writer)
        while phone.returncode is None and converter.returncode is None:
            await asyncio.sleep(0.2)
            if rotation_offset != offset or selected_camera() != facing:
                return
        raise RuntimeError("Phone camera stream exited")
    finally:
        if phone is not None:
            await stop(phone)
        if converter is not None:
            await stop(converter)


async def idle_frames(device: str) -> None:
    writer = await asyncio.create_subprocess_exec(
        "ffmpeg", "-loglevel", "error", "-re", "-f", "lavfi", "-i",
        f"color=black:size={WIDTH}x{HEIGHT}:rate=30", "-pix_fmt", "yuv420p",
        "-f", "v4l2", device,
    )
    try:
        await writer.wait()
    finally:
        await stop(writer)


async def publish_camera(device: str) -> None:
    """Expose the ready capture device to PipeWire camera clients."""
    while True:
        try:
            dump = await asyncio.create_subprocess_exec("pw-dump", stdout=asyncio.subprocess.PIPE)
            output, _ = await dump.communicate()
            if dump.returncode == 0:
                sources = {}
                for entry in json.loads(output):
                    props = entry.get("info", {}).get("props", {})
                    if props.get("media.class") == "Video/Source" and props.get("api.v4l2.path") == device:
                        sources[entry["id"]] = props
                fallback = [node_id for node_id, props in sources.items()
                            if props.get("node.name") == "caelestia_phone_camera"]
                if len(sources) > len(fallback):
                    for node_id in fallback:
                        destroy = await asyncio.create_subprocess_exec("pw-cli", "destroy", str(node_id))
                        await destroy.wait()
                elif not sources:
                    config = (
                        "{ factory.name = api.v4l2.source "
                        f"api.v4l2.path = {json.dumps(device)} "
                        'node.name = caelestia_phone_camera node.description = "Caelestia Phone Camera" '
                        "media.class = Video/Source object.linger = true }"
                    )
                    publish = await asyncio.create_subprocess_exec("pw-cli", "create-node", "spa-node-factory", config)
                    await publish.wait()
        except (OSError, ValueError) as error:
            print(f"Could not publish the webcam to PipeWire: {error}", flush=True)
        await asyncio.sleep(10)


async def serve(device: str) -> None:
    with open(device, "rb", buffering=0) as events:
        fcntl.ioctl(events, SUBSCRIBE_EVENT, struct.pack("=8I", CLIENT_USAGE, 0, 1, 0, 0, 0, 0, 0))
        poll = select.poll()
        poll.register(events, select.POLLPRI)
        # A new loopback device may inherit a browser's probe format. Lock the
        # format we actually write before advertising it to camera clients.
        for args in (
            ("-c", "keep_format=0"),
            (f"--set-fmt-video-out=width={WIDTH},height={HEIGHT},pixelformat=YU12",),
            ("-c", "keep_format=1"),
        ):
            configure = await asyncio.create_subprocess_exec("v4l2-ctl", "-d", device, *args)
            if await configure.wait():
                raise RuntimeError("Could not configure virtual webcam format")
        publication = asyncio.create_task(publish_camera(device))
        producer = None
        active = False
        retry = 0.0
        try:
            while True:
                while poll.poll(0):
                    event = bytearray(136)
                    fcntl.ioctl(events, DEQUEUE_EVENT, event)
                    active = bool(struct.unpack_from("=I", event, 8)[0])
                now = asyncio.get_running_loop().time()
                if producer and producer.done():
                    try:
                        producer.result()
                    except Exception as error:
                        print(f"Webcam producer stopped: {error!r}", flush=True)
                    retry = now + 3 if producer.exception() else 0
                    producer = None
                selection = read_json(CONFIG_DIR / "camera-sidebar.json", {})
                device_id = selection.get("id", "") if isinstance(selection, dict) else ""
                use_camera = bool(device_id and active and not preview_active())
                desired = f"camera:{device_id}" if use_camera else "idle"
                if producer and producer.get_name() != desired:
                    producer.cancel()
                    await asyncio.gather(producer, return_exceptions=True)
                    producer = None
                    retry = 0
                if producer is None and now >= retry:
                    operation = capture(device_id, device) if use_camera else idle_frames(device)
                    producer = asyncio.create_task(operation, name=desired)
                await asyncio.sleep(0.1)
        finally:
            publication.cancel()
            await asyncio.gather(publication, return_exceptions=True)
            if producer:
                producer.cancel()
                await asyncio.gather(producer, return_exceptions=True)


if __name__ == "__main__":
    def rotate(amount: int) -> None:
        global rotation_offset
        rotation_offset = (rotation_offset + amount) % 360
        try:
            write_json_atomic(CONFIG_DIR / "webcam-rotation.json", {"angle": rotation_offset})
        except OSError as error:
            print(f"Could not save webcam rotation: {error}", flush=True)

    async def main() -> None:
        loop = asyncio.get_running_loop()
        loop.add_signal_handler(signal.SIGUSR1, rotate, -90)
        loop.add_signal_handler(signal.SIGUSR2, rotate, 90)
        # The existing service still passes a legacy serial before the video device.
        await serve(sys.argv[-1])

    asyncio.run(main())
