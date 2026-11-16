#!/usr/bin/env python3
"""Lightweight official ESP32-S3 flashing entry point.

This is the everyday path.  Advanced recovery leases and the security monitor
are intentionally kept out of this module and remain available through
``device.py security-monitor``.
"""
from __future__ import annotations

import argparse
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys


CHIP = "esp32s3"
CONFIRM_PREFIX = "FLASH"


class FlashError(RuntimeError):
    pass


def require_port(port: str) -> None:
    if not port.startswith("/dev/"):
        raise FlashError("serial port must be an absolute /dev path")
    if not Path(port).exists():
        raise FlashError(f"serial port does not exist: {port}")


def require_unoccupied(port: str, *, runner=subprocess.run) -> None:
    """Reject a port held by another process before invoking esptool."""
    result = runner(["lsof", "--", port], capture_output=True, text=True)
    if result.returncode == 0 and result.stdout.strip():
        raise FlashError(f"serial port is occupied: {port}")
    if result.returncode not in (0, 1):
        raise FlashError("could not verify serial port occupancy")


def image_sha(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def parse_image(value: str) -> tuple[str, Path]:
    if "=" not in value:
        raise FlashError("--image must use ADDRESS=PATH")
    address, raw_path = value.split("=", 1)
    if not address or not raw_path:
        raise FlashError("--image must use ADDRESS=PATH")
    path = Path(raw_path).resolve()
    if not path.is_file() or path.is_symlink():
        raise FlashError(f"image is missing: {path}")
    return address, path


def esptool_command(port: str, action: str, images: list[tuple[str, Path]]) -> list[str]:
    tool = shutil.which("esptool") or shutil.which("esptool.py")
    if tool:
        command = [tool]
    else:
        command = [sys.executable, "-m", "esptool"]
    command += ["--chip", CHIP, "--port", port, action]
    for address, path in images:
        command.extend([address, str(path)])
    return command


def probe(port: str, *, runner=subprocess.run) -> subprocess.CompletedProcess:
    require_port(port)
    require_unoccupied(port, runner=runner)
    command = esptool_command(port, "chip-id", [])
    result = runner(command, check=False, text=True)
    if result.returncode != 0:
        raise FlashError(result.stderr.strip() or "ROM handshake/chip probe failed")
    # esptool versions differ: chip identification may be printed on stdout
    # or stderr even when the command succeeds.  Both streams are probe
    # evidence; a nonzero exit remains a hard failure above.
    output = f"{result.stdout or ''}\n{result.stderr or ''}".lower()
    if "esp32-s3" not in output and "esp32s3" not in output:
        raise FlashError("ROM probe did not identify ESP32-S3")
    return result


def confirmation_token(port: str, images: list[tuple[str, Path]]) -> str:
    digest = hashlib.sha256()
    digest.update(port.encode())
    for address, path in images:
        digest.update(address.encode())
        digest.update(image_sha(path).encode())
    return f"{CONFIRM_PREFIX} {port} {digest.hexdigest()}"


def flash(port: str, images: list[tuple[str, Path]], confirmation: str, *, runner=subprocess.run) -> subprocess.CompletedProcess:
    expected = confirmation_token(port, images)
    if confirmation != expected:
        raise FlashError(f"explicit confirmation required: {expected}")
    probe(port, runner=runner)
    result = runner(esptool_command(port, "write-flash", images), check=False, text=True)
    if result.returncode != 0:
        raise FlashError(result.stderr.strip() or "flash failed")
    return result


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", required=True)
    parser.add_argument("action", choices=("probe", "flash"))
    parser.add_argument("--image", action="append", default=[], help="flash image as ADDRESS=PATH")
    parser.add_argument("--confirm", default="", help="exact token printed by a prior probe")
    args = parser.parse_args(argv)
    images = [parse_image(item) for item in args.image]
    if args.action == "probe":
        result = probe(args.port)
        print(result.stdout, end="")
        print(f"confirmation: {confirmation_token(args.port, images)}")
        return 0
    if not images:
        raise FlashError("flash requires at least one --image")
    result = flash(args.port, images, args.confirm)
    print(result.stdout, end="")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except FlashError as error:
        print(f"flash refused: {error}", file=sys.stderr)
        raise SystemExit(2)
