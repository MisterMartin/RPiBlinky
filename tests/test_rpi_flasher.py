import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import Mock

from rpi_flasher import Settings, load_settings, run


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

    def test_rejects_odd_or_non_positive_patterns(self) -> None:
        for pattern in ("0.1", "0.1, 0", "0.1, nan"):
            with self.subTest(pattern=pattern), self.assertRaises(ValueError):
                self.load(f"[led]\npin = 17\nactive_high = true\npattern = {pattern}\n")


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


if __name__ == "__main__":
    unittest.main()
