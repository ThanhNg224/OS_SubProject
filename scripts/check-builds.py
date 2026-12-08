#!/usr/bin/env python3
"""Build the two assignment kernels from an isolated Git archive."""
from pathlib import Path
import struct
import subprocess
import tarfile
import tempfile


BUILD_ARTIFACTS = ("kernel.o", "kernel.bin", "loader.bin")
ELF32_HEADER = struct.Struct("<16sHHIIIIIHHHHHH")


def verify_artifacts(output, label):
    kernel = output / "kernel.o"
    try:
        with kernel.open("rb") as stream:
            header = stream.read(ELF32_HEADER.size)
        loader = (output / "loader.bin").read_bytes()
        binary = (output / "kernel.bin").stat()
    except OSError as error:
        raise RuntimeError(f"{label}: missing or unreadable build artifact: {error}") from error

    if len(header) != ELF32_HEADER.size:
        raise RuntimeError(f"{label}: truncated ELF header")
    fields = ELF32_HEADER.unpack(header)
    ident, elf_type, machine, version, entry, phoff = fields[:6]
    ehsize, phentsize, phnum = fields[8:11]
    if ident[:7] != b"\x7fELF\x01\x01\x01" or (elf_type, machine, version) != (2, 3, 1):
        raise RuntimeError(f"{label}: kernel is not a little-endian i386 ELF executable")
    if (
        entry == 0 or ehsize != ELF32_HEADER.size or phoff < ehsize
        or phentsize != 32 or phnum == 0 or phoff + phentsize * phnum > kernel.stat().st_size
    ):
        raise RuntimeError(f"{label}: missing or truncated ELF program headers")
    if len(loader) != 512 or loader[510:512] != b"\x55\xaa":
        raise RuntimeError(f"{label}: loader is not a valid-size boot sector")
    if not binary.st_size:
        raise RuntimeError(f"{label}: empty kernel binary")


def check_build(root, subdir):
    source = root / subdir
    output = source / "build"
    subprocess.run(["make", "-C", str(source), "clean"], check=True)
    leftovers = [name for name in BUILD_ARTIFACTS if (output / name).exists()]
    if leftovers:
        raise RuntimeError(f"{subdir}: clean left stale build artifacts: {', '.join(leftovers)}")
    subprocess.run(["make", "-C", str(source), "-j2"], check=True)
    verify_artifacts(output, subdir)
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
