import importlib.util
import os
from pathlib import Path
import unittest
from unittest import mock


ROOT = Path(__file__).resolve().parents[3]
SPEC = importlib.util.spec_from_file_location("host_check", ROOT / "scripts/check.py")
HOST_CHECK = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(HOST_CHECK)


class HostCompilerPreflightTest(unittest.TestCase):
    def test_recognizes_bare_and_absolute_target_tools(self):
        self.assertTrue(HOST_CHECK._is_espressif_tool("xtensa-esp32s3-elf-g++"))
        self.assertTrue(HOST_CHECK._is_espressif_tool(
            "/Users/test/.espressif/tools/riscv32-esp-elf/bin/riscv32-esp-elf-g++"
        ))

    def test_resolves_configured_host_command_to_executable(self):
        with mock.patch.dict(os.environ, {"CXX": "host-cxx"}, clear=False), \
                mock.patch.object(HOST_CHECK.shutil, "which", return_value="/usr/bin/clang++"):
            self.assertEqual(
                HOST_CHECK._host_tool("CXX", ("clang++",)), "/usr/bin/clang++"
            )

    def test_replaces_bare_target_command_after_path_resolution(self):
        def which(command):
            return {
                "xtensa-esp32s3-elf-g++": "/opt/esp/xtensa-esp32s3-elf-g++",
                "/usr/bin/clang++": "/usr/bin/clang++",
            }.get(command)

        with mock.patch.dict(os.environ, {"CXX": "xtensa-esp32s3-elf-g++"}, clear=False), \
                mock.patch.object(HOST_CHECK.shutil, "which", side_effect=which):
            self.assertEqual(
                HOST_CHECK._host_tool("CXX", ("/usr/bin/clang++",)), "/usr/bin/clang++"
            )

