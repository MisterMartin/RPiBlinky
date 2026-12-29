#!/usr/bin/env python3
"""Flash a Raspberry Pi LED using a configurable repeating pattern."""

import argparse
import configparser
import logging
import re
import signal
import sys
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Optional, Sequence, Tuple

if sys.version_info < (3, 7):
    raise SystemExit("RpiFlasher requires Python 3.7 or newer.")

MAX_PIN = 27  # Highest BCM GPIO on the Raspberry Pi header.
MAX_DURATION = 3600.0  # Seconds.
MODEL_FILE = Path("/proc/device-tree/model")
LEDS_DIR = Path("/sys/class/leds")
BOARD_LED_NAMES = ("ACT", "led0")  # led0 is the name used by older kernels.


class SetupError(Exception):
    """A problem that retrying cannot fix."""


@dataclass(frozen=True)
class Settings:
    pin: Optional[int]  # None selects the built-in LED.
    active_high: bool
    pattern: Tuple[float, ...]


def load_settings(path: Path) -> Settings:
    parser = configparser.ConfigParser()
    try:
        if not parser.read(path):
            raise ValueError("file not found or unreadable")
        section = parser["led"]
        pin_text = section.get("pin", "auto").strip().lower()
        pin = None if pin_text == "auto" else int(pin_text)
        active_high = section.getboolean("active_high", fallback=True)
        pattern = tuple(float(value.strip()) for value in section["pattern"].split(","))
    except KeyError as exc:
        raise ValueError(
            f"Invalid LED configuration in {path}: missing {exc}"
        ) from exc
    except (configparser.Error, ValueError) as exc:
        raise ValueError(f"Invalid LED configuration in {path}: {exc}") from exc

    if pin is not None and not 0 <= pin <= MAX_PIN:
        raise ValueError(
            f"LED pin must be auto or a BCM GPIO number from 0 to {MAX_PIN}"
        )
    if not pattern or len(pattern) % 2:
        raise ValueError("Pattern must contain an even number of on/off durations")
    # Written so that NaN, which fails every comparison, is rejected too.
    if not all(0 < duration <= MAX_DURATION for duration in pattern):
        raise ValueError(
            "Pattern durations must be greater than zero and at most "
            f"{MAX_DURATION:g} seconds"
        )

    return Settings(pin=pin, active_high=active_high, pattern=pattern)


def detect_model(model_file: Path = MODEL_FILE) -> str:
    """Return the Raspberry Pi model name, or raise SetupError on other systems."""
    try:
        model = model_file.read_text(encoding="utf-8", errors="replace").strip("\0\n ")
    except OSError:
        model = "unknown"
    if not model.startswith("Raspberry Pi"):
        raise SetupError(f"This is not a Raspberry Pi (model: {model})")
    return model


class BoardLed:
    """The built-in activity LED, controlled through the kernel's LED interface.

    The kernel knows which GPIO each model uses. It should also know the polarity,
    but active_high=False corrects an LED that is lit when it should be off.
    """

    def __init__(self, active_high: bool = True, leds_dir: Path = LEDS_DIR) -> None:
        for name in BOARD_LED_NAMES:
            if (leds_dir / name).is_dir():
                self._dir = leds_dir / name
                break
        else:
            raise OSError(f"No built-in activity LED found in {leds_dir}")

        maximum = (self._dir / "max_brightness").read_text().strip()
        self._on, self._off = (maximum, "0") if active_high else ("0", maximum)
        # The active trigger is shown in brackets, such as "none [mmc0] timer".
        active = re.search(r"\[(.+?)\]", (self._dir / "trigger").read_text())
        self._original_trigger = active.group(1) if active else "none"
        self._write("trigger", "none")

    def _write(self, name: str, value: str) -> None:
        (self._dir / name).write_text(value)

    def on(self) -> None:
        self._write("brightness", self._on)

    def off(self) -> None:
        self._write("brightness", self._off)

    def close(self) -> None:
        """Give the LED back to its original use, normally SD card activity."""
        self._write("trigger", self._original_trigger)


def create_led(pin: Optional[int], active_high: bool):
    if pin is None:
        return BoardLed(active_high)

    try:
        from gpiozero import LED
    except ImportError as exc:
        raise SetupError(
            "A numbered pin needs the GPIO packages: "
            "sudo apt install python3-gpiozero python3-lgpio"
        ) from exc

    return LED(pin, active_high=active_high)


def run(
    settings: Settings,
    stop_event: threading.Event,
    led_factory: Callable[[Optional[int], bool], object] = create_led,
) -> None:
    led = led_factory(settings.pin, settings.active_high)
    try:
        index = 0
        while not stop_event.is_set():
            if index % 2 == 0:
                led.on()
            else:
                led.off()
            if stop_event.wait(settings.pattern[index]):
                break
            index = (index + 1) % len(settings.pattern)
    finally:
        led.off()
        led.close()


def main(argv: Optional[Sequence[str]] = None) -> int:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument(
        "--config",
        type=Path,
        default=Path(__file__).with_name("config.ini"),
        help="path to the LED configuration file (default: config.ini beside this program)",
    )
    args = cli.parse_args(argv)

    try:
        settings = load_settings(args.config)
    except ValueError as exc:
        cli.error(str(exc))

    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    stop_event = threading.Event()

    def request_stop(signum: int, _frame: object) -> None:
        logging.info("Received signal %s; turning LED off", signum)
        stop_event.set()

    signal.signal(signal.SIGTERM, request_stop)
    signal.signal(signal.SIGINT, request_stop)

    try:
        model = detect_model()
        target = "built-in LED" if settings.pin is None else f"BCM GPIO {settings.pin}"
        logging.info("Flashing %s on %s", target, model)
        run(settings, stop_event)
    except SetupError as exc:
        logging.error("%s", exc)
        return 2
    except OSError as exc:
        logging.error("Cannot control the LED: %s", exc)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
