import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import Mock, call, patch

from rpi_flasher import (
    BoardLed,
    Settings,
    SetupError,
    create_led,
    detect_model,
    load_settings,
    run,
)


class LoadSettingsTests(unittest.TestCase):
    def load(self, contents: str) -> Settings:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "config.ini"
            path.write_text(contents, encoding="utf-8")
            return load_settings(path)

    def test_reads_led_settings(self) -> None:
        settings = self.load(
            "[led]\npin = 22\nactive_high = false\npattern = 0.1, 1, 2, 3\n"
        )
        self.assertEqual(settings, Settings(22, False, (0.1, 1.0, 2.0, 3.0)))

    def test_rejects_invalid_patterns(self) -> None:
        for pattern in ("", "0.1", "0.1, 0", "0.1, -1", "0.1, nan", "0.1, inf", "1e30, 1"):
            with self.subTest(pattern=pattern), self.assertRaises(ValueError):
                self.load(f"[led]\npin = 17\nactive_high = true\npattern = {pattern}\n")

    def test_active_high_defaults_to_true(self) -> None:
        settings = self.load("[led]\npin = 17\npattern = 0.1, 1\n")
        self.assertIs(settings.active_high, True)

    def test_auto_pin_is_the_default(self) -> None:
        for line in ("", "pin = auto\n", "pin = AUTO\n"):
            with self.subTest(line=line):
                self.assertIsNone(self.load(f"[led]\n{line}pattern = 0.1, 1\n").pin)

    def test_accepts_only_header_gpio_pins(self) -> None:
        for pin in (0, 27):
            with self.subTest(pin=pin):
                self.assertEqual(
                    self.load(f"[led]\npin = {pin}\npattern = 0.1, 1\n").pin, pin
                )
        for pin in (-1, 28, "x"):
            with self.subTest(pin=pin), self.assertRaises(ValueError):
                self.load(f"[led]\npin = {pin}\npattern = 0.1, 1\n")

    def test_names_missing_settings(self) -> None:
        cases = {
            "led": "[other]\npin = 17\n",
            "pattern": "[led]\npin = 17\n",
        }
        for name, contents in cases.items():
            with self.subTest(missing=name):
                with self.assertRaisesRegex(ValueError, f"missing '{name}'"):
                    self.load(contents)

    def test_rejects_malformed_files(self) -> None:
        cases = {
            "no section header": "pin = 17\n",
            "duplicate key": "[led]\npin = 17\npin = 18\npattern = 0.1, 1\n",
        }
        for name, contents in cases.items():
            with self.subTest(name), self.assertRaises(ValueError):
                self.load(contents)

    def test_rejects_missing_file(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaisesRegex(ValueError, "not found"):
                load_settings(Path(directory) / "missing.ini")

    def test_shipped_config_is_valid(self) -> None:
        settings = load_settings(Path(__file__).parent.parent / "config.ini")
        self.assertIsNone(settings.pin)


class DetectModelTests(unittest.TestCase):
    def test_returns_raspberry_pi_model(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "model"
            path.write_bytes(b"Raspberry Pi Zero W Rev 1.1\0")
            self.assertEqual(detect_model(path), "Raspberry Pi Zero W Rev 1.1")

    def test_rejects_other_systems(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "model"
            with self.assertRaises(SetupError):
                detect_model(path)
            path.write_bytes(b"Some Other Board\0")
            with self.assertRaisesRegex(SetupError, "Some Other Board"):
                detect_model(path)


class BoardLedTests(unittest.TestCase):
    def setUp(self) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.leds_dir = Path(directory.name)

    def add_led(self, name: str) -> Path:
        led = self.leds_dir / name
        led.mkdir()
        (led / "trigger").write_text("none timer [mmc0] default-on\n")
        (led / "max_brightness").write_text("255\n")
        (led / "brightness").write_text("0\n")
        return led

    def test_controls_led_and_restores_trigger(self) -> None:
        for name in ("led0", "ACT"):  # ACT is preferred once both exist.
            with self.subTest(name=name):
                files = self.add_led(name)
                led = BoardLed(leds_dir=self.leds_dir)
                self.assertEqual((files / "trigger").read_text(), "none")
                led.on()
                self.assertEqual((files / "brightness").read_text(), "255")
                led.off()
                self.assertEqual((files / "brightness").read_text(), "0")
                led.close()
                self.assertEqual((files / "trigger").read_text(), "mmc0")

    def test_active_low_inverts_brightness(self) -> None:
        files = self.add_led("ACT")
        led = BoardLed(False, self.leds_dir)
        led.on()
        self.assertEqual((files / "brightness").read_text(), "0")
        led.off()
        self.assertEqual((files / "brightness").read_text(), "255")

    def test_reports_missing_led(self) -> None:
        with self.assertRaisesRegex(OSError, "No built-in activity LED"):
            BoardLed(leds_dir=self.leds_dir)


class CreateLedTests(unittest.TestCase):
    def test_passes_polarity_to_built_in_led(self) -> None:
        with patch("rpi_flasher.BoardLed") as board_led:
            create_led(None, False)
        board_led.assert_called_once_with(False)

    def test_reports_missing_gpio_packages(self) -> None:
        with patch.dict("sys.modules", {"gpiozero": None}):
            with self.assertRaisesRegex(SetupError, "python3-gpiozero"):
                create_led(17, True)


class RunTests(unittest.TestCase):
    def test_cycles_on_off_and_closes_led_when_stopped(self) -> None:
        led = Mock()
        stop_event = Mock()
        stop_event.is_set.return_value = False
        stop_event.wait.side_effect = [False, True]

        run(Settings(17, True, (0.1, 0.2)), stop_event, lambda _pin, _active: led)

        led.on.assert_called_once_with()
        led.off.assert_called()
        led.close.assert_called_once_with()
        self.assertEqual(stop_event.wait.call_args_list[0].args, (0.1,))
        self.assertEqual(stop_event.wait.call_args_list[1].args, (0.2,))

    def test_repeats_pattern(self) -> None:
        led = Mock()
        stop_event = Mock()
        stop_event.is_set.return_value = False
        stop_event.wait.side_effect = [False, False, False, True]

        run(Settings(17, True, (0.1, 0.2)), stop_event, lambda _pin, _active: led)

        self.assertEqual(
            stop_event.wait.call_args_list, [call(0.1), call(0.2), call(0.1), call(0.2)]
        )
        self.assertEqual(
            led.mock_calls,
            [call.on(), call.off(), call.on(), call.off(), call.off(), call.close()],
        )


if __name__ == "__main__":
    unittest.main()
