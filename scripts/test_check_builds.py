"""Regression tests for the host-side build integrity gate; no guest is run."""
import importlib.util
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("check_builds", HERE / "check-builds.py")
build = importlib.util.module_from_spec(spec)
spec.loader.exec_module(build)


class BuildArtifactTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.output = self.root / "project" / "build"
        self.output.mkdir(parents=True)
        header = build.ELF32_HEADER.pack(
            b"\x7fELF\x01\x01\x01", 2, 3, 1, 0x1000, 52, 0, 0, 52, 32, 1, 0, 0, 0
        )
        (self.output / "kernel.o").write_bytes(header + bytes(32))
        (self.output / "kernel.bin").write_bytes(b"compiled")
        (self.output / "loader.bin").write_bytes(bytes(510) + b"\x55\xaa")

    def test_accepts_complete_artifacts(self):
        build.verify_artifacts(self.output, "fixture")

    def test_rejects_short_elf_header(self):
        kernel = self.output / "kernel.o"
        kernel.write_bytes(kernel.read_bytes()[:20])
        with self.assertRaisesRegex(RuntimeError, "truncated ELF header"):
            build.verify_artifacts(self.output, "fixture")

    def test_rejects_truncated_program_header_table(self):
        kernel = self.output / "kernel.o"
        kernel.write_bytes(kernel.read_bytes()[:-1])
        with self.assertRaisesRegex(RuntimeError, "truncated ELF program headers"):
            build.verify_artifacts(self.output, "fixture")

    def test_rejects_loader_without_boot_signature(self):
        (self.output / "loader.bin").write_bytes(bytes(512))
        with self.assertRaisesRegex(RuntimeError, "boot sector"):
            build.verify_artifacts(self.output, "fixture")

    def test_rejects_stale_clean_output_without_building(self):
        with patch.object(build.subprocess, "run") as run:
            with self.assertRaisesRegex(RuntimeError, "clean left stale build artifacts"):
                build.check_build(self.root, "project")
            run.assert_called_once()
            self.assertEqual(run.call_args.args[0][-1], "clean")
