import importlib.util
from pathlib import Path
import tempfile
import unittest


ROOT = Path(__file__).parents[1]
spec = importlib.util.spec_from_file_location("flash", ROOT / "flash.py")
flash = importlib.util.module_from_spec(spec)
spec.loader.exec_module(flash)


class Result:
    def __init__(self, code=0, stdout="Chip is ESP32-S3\n", stderr=""):
        self.returncode = code
        self.stdout = stdout
        self.stderr = stderr


class LightweightFlashTests(unittest.TestCase):
    def test_probe_checks_port_chip_and_rom_handshake(self):
        with tempfile.TemporaryDirectory() as directory:
            port = "/dev/null"
            calls = []

            def runner(command, **kwargs):
                calls.append(command)
                if command[0] == "lsof":
                    return Result(1, "", "")
                return Result()

            result = flash.probe(port, runner=runner)
            self.assertIn("ESP32-S3", result.stdout)
            self.assertEqual(calls[0][:2], ["lsof", "--"])
            self.assertIn("chip-id", calls[1])

    def test_probe_accepts_chip_identity_on_stderr(self):
        def runner(command, **kwargs):
            if command[0] == "lsof":
                return Result(1, "", "")
            return Result(0, "", "Chip is ESP32-S3\n")

        result = flash.probe("/dev/null", runner=runner)
        self.assertIn("ESP32-S3", result.stderr)

    def test_occupied_port_is_rejected_before_probe(self):
        with tempfile.TemporaryDirectory() as directory:
            port = "/dev/null"

            def runner(command, **kwargs):
                return Result(0, "python 123 user 3u CHR 1,2 /serial\n", "")

            with self.assertRaisesRegex(flash.FlashError, "occupied"):
                flash.probe(port, runner=runner)

    def test_non_s3_rom_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            port = "/dev/null"

            def runner(command, **kwargs):
                if command[0] == "lsof":
                    return Result(1, "", "")
                return Result(0, "Chip is ESP32\n", "")

            with self.assertRaisesRegex(flash.FlashError, "ESP32-S3"):
                flash.probe(port, runner=runner)

    def test_flash_requires_exact_confirmation_before_write(self):
        with tempfile.TemporaryDirectory() as directory:
            port = "/dev/null"
            image = Path(directory) / "app.bin"
            image.write_bytes(b"candidate")
            calls = []

            def runner(command, **kwargs):
                calls.append(command)
                if command[0] == "lsof":
                    return Result(1, "", "")
                return Result()

            images = [("0x10000", image)]
            with self.assertRaisesRegex(flash.FlashError, "explicit confirmation"):
                flash.flash(port, images, "yes", runner=runner)
            self.assertEqual(len(calls), 0)

    def test_flash_probe_then_writes_after_confirmation(self):
        with tempfile.TemporaryDirectory() as directory:
            port = "/dev/null"
            image = Path(directory) / "app.bin"
            image.write_bytes(b"candidate")
            calls = []

            def runner(command, **kwargs):
                calls.append(command)
                if command[0] == "lsof":
                    return Result(1, "", "")
                return Result()

            images = [("0x10000", image)]
            token = flash.confirmation_token(port, images)
            flash.flash(port, images, token, runner=runner)
            self.assertIn("chip-id", calls[1])
            self.assertIn("write-flash", calls[2])


if __name__ == "__main__":
    unittest.main()
