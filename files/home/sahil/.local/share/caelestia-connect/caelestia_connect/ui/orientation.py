"""Read orientation from the optional Android companion over an ADB tunnel."""
from __future__ import annotations

import asyncio


class OrientationCompanion:
    def __init__(self, adb: str, serial: str) -> None:
        self.adb, self.serial = adb, serial
        self.rotation: int | None = None
        self.port: str | None = None
        self.writer: asyncio.StreamWriter | None = None
        self.task: asyncio.Task | None = None
        self.started = False

    async def _run(self, *args: str) -> tuple[int, str]:
        process = await asyncio.create_subprocess_exec(
            self.adb, "-s", self.serial, *args,
            stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL,
        )
        try:
            output, _ = await asyncio.wait_for(process.communicate(), 5)
        except TimeoutError:
            process.kill()
            await process.wait()
            raise
        return process.returncode, output.decode(errors="replace").strip()

    async def start(self) -> bool:
        try:
            status, output = await self._run(
                "shell", "am", "start-foreground-service", "-n",
                "org.caelestia.orientation/.OrientationService",
            )
            if status or "Error" in output or "Exception" in output:
                return False
            self.started = True
            status, port = await self._run("forward", "tcp:0", "tcp:49381")
            if status or not port.isdigit():
                await self.close()
                return False
            self.port = port
            for _ in range(10):
                try:
                    reader, self.writer = await asyncio.open_connection("127.0.0.1", int(port))
                    break
                except OSError:
                    await asyncio.sleep(0.2)
            else:
                await self.close()
                return False
            self.task = asyncio.create_task(self._read(reader))
            return True
        except (OSError, TimeoutError):
            await self.close()
            return False

    async def _read(self, reader: asyncio.StreamReader) -> None:
        try:
            while line := await reader.readline():
                try:
                    value = int(line)
                except ValueError:
                    continue
                if value in (0, 90, 180, 270):
                    self.rotation = value
        except (OSError, ConnectionError):
            pass
        finally:
            self.rotation = None

    async def close(self) -> None:
        if self.task:
            self.task.cancel()
            await asyncio.gather(self.task, return_exceptions=True)
            self.task = None
        if self.writer:
            self.writer.close()
            try:
                await self.writer.wait_closed()
            except OSError:
                pass
            self.writer = None
        try:
            if self.port:
                await self._run("forward", "--remove", f"tcp:{self.port}")
            if self.started:
                await self._run("shell", "am", "stopservice", "-n", "org.caelestia.orientation/.OrientationService")
        except (OSError, TimeoutError):
            pass
        self.port = None
        self.started = False
