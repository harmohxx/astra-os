#!/usr/bin/env python3
"""Structural tests for the recovery initramfs builder (stdlib only)."""

import gzip
import importlib.util
import pathlib
import tempfile
import unittest


ROOT = pathlib.Path(__file__).resolve().parents[1]
BUILDER_PATH = ROOT / "tools" / "astra_initramfs_builder.py"
SPEC = importlib.util.spec_from_file_location("astra_initramfs_builder", BUILDER_PATH)
builder = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(builder)


def entries(archive):
    data = gzip.open(archive, "rb").read()
    result, position = {}, 0
    while position + 110 <= len(data):
        header = data[position:position + 110]
        position += 110
        fields = [int(header[offset:offset + 8], 16) for offset in range(6, 110, 8)]
        mode, size, namesize = fields[1], fields[6], fields[11]
        name = data[position:position + namesize - 1].decode()
        position = (position + namesize + 3) & ~3
        result[name] = (mode, fields[9], fields[10])
        position = (position + size + 3) & ~3
        if name == "TRAILER!!!":
            return result
    raise AssertionError("missing CPIO trailer")


class InitramfsBuilderTests(unittest.TestCase):
    def test_runtime_entries_and_deterministic_gzip(self):
        original_out = builder.OUT_DIR
        try:
            with tempfile.TemporaryDirectory() as directory:
                builder.OUT_DIR = directory
                # The fixture only tests CPIO construction; a real build requires
                # a Linux static BusyBox binary and is exercised in CI/Docker.
                builder.build_initramfs(str(pathlib.Path(__file__).resolve()))
                first = pathlib.Path(directory, "astra_initramfs.cpio.gz").read_bytes()
                builder.build_initramfs(str(pathlib.Path(__file__).resolve()))
                second = pathlib.Path(directory, "astra_initramfs.cpio.gz").read_bytes()
                self.assertEqual(first, second)
                archive_entries = entries(pathlib.Path(directory, "astra_initramfs.cpio.gz"))
                self.assertEqual(archive_entries["bin/sh"][0] & 0o170000, 0o120000)
                self.assertEqual(archive_entries["dev/console"], (0o020600, 5, 1))
                self.assertIn("bin/busybox", archive_entries)
                self.assertIn("init", archive_entries)
        finally:
            builder.OUT_DIR = original_out


if __name__ == "__main__":
    unittest.main()
