#!/usr/bin/env python3
"""Build the two assignment kernels from an isolated Git archive."""
from pathlib import Path
import subprocess
import tarfile
import tempfile


def check_build(root, subdir):
    source = root / subdir
    subprocess.run(["make", "-C", str(source), "clean"], check=True)
    subprocess.run(["make", "-C", str(source), "-j2"], check=True)
    output = source / "build"
    kernel = (output / "kernel.o").read_bytes()
    loader = (output / "loader.bin").read_bytes()
    if kernel[:6] != b"\x7fELF\x01\x01" or kernel[18:20] != b"\x03\x00":
        raise RuntimeError(f"{subdir}: kernel is not little-endian i386 ELF")
    if len(loader) != 512 or loader[510:512] != b"\x55\xaa":
        raise RuntimeError(f"{subdir}: loader is not a valid-size boot sector")
    if not (output / "kernel.bin").stat().st_size:
        raise RuntimeError(f"{subdir}: empty kernel binary")
    print(f"Verified {subdir} kernel and boot sector", flush=True)


def main():
    repo = Path(__file__).resolve().parent.parent
    with tempfile.TemporaryDirectory(prefix="pintos-builds-") as temp:
        root = Path(temp)
        archive = root / "source.tar"
        subprocess.run(
            ["git", "archive", "--output", str(archive), "HEAD"], cwd=repo, check=True
        )
        with tarfile.open(archive) as source:
            source.extractall(root, filter="data")
        for subdir in ("B1/src/threads", "B2/src/userprog"):
            check_build(root, subdir)


if __name__ == "__main__":
    main()
