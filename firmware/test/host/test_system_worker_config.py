"""Guard the product candidate's system-worker memory placement."""

from pathlib import Path
import importlib.util
import sys
import unittest


ROOT = Path(__file__).resolve().parents[3]


def config_values(path: Path) -> dict[str, str]:
    values = {}
    for line in path.read_text().splitlines():
        if line.startswith("CONFIG_") and "=" in line:
            key, value = line.split("=", 1)
            values[key] = value
    return values


class SystemWorkerConfigTest(unittest.TestCase):
    def test_large_system_workers_use_external_stack_memory(self):
        values = config_values(ROOT / "firmware/sdkconfig.defaults")
        self.assertEqual(values["CONFIG_BROOKESIA_SYSTEM_CORE_WORKER_STACK_SIZE"], "94208")
        self.assertEqual(values["CONFIG_BROOKESIA_SYSTEM_CORE_WORKER_STACK_IN_EXT"], "y")

    def test_candidate_builder_pins_external_system_worker_stacks(self):
        source = ROOT / "scripts/firmware/build_patched_firmware.py"
        sys.path.insert(0, str(source.parent))
        spec = importlib.util.spec_from_file_location("build_patched_firmware", source)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        prepared = module.configure_performance(
            "CONFIG_BROOKESIA_SYSTEM_CORE_WORKER_STACK_SIZE=94208\n"
            "# CONFIG_BROOKESIA_SYSTEM_CORE_WORKER_STACK_IN_EXT is not set\n"
        )
        self.assertIn("CONFIG_BROOKESIA_SYSTEM_CORE_WORKER_STACK_IN_EXT=y", prepared.splitlines())


if __name__ == "__main__":
    unittest.main()
