#!/usr/bin/env python3
"""Flash a Raspberry Pi GPIO LED using a configurable repeating pattern."""

import argparse
import configparser
import logging
import math
import signal
import sys
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Optional, Sequence, Tuple

if sys.version_info < (3, 9):
    raise SystemExit("RpiFlasher requires Python 3.9 or newer.")


@dataclass(frozen=True)
class Settings:
    pin: int
    active_high: bool
    pattern: Tuple[float, ...]


def load_settings(path: Path) -> Settings:
    parser = configparser.ConfigParser()
    if not parser.read(path):
        raise ValueError(f"Configuration file not found or unreadable: {path}")

    try:
        section = parser["led"]
        pin = section.getint("pin")
        active_high = section.getboolean("active_high")
        pattern = tuple(float(value.strip()) for value in section["pattern"].split(","))
    except (KeyError, ValueError) as exc:
        raise ValueError(f"Invalid LED configuration in {path}: {exc}") from exc

    if pin < 0:
        raise ValueError("LED pin must be a non-negative BCM GPIO number")
    if not pattern or len(pattern) % 2:
        raise ValueError("Pattern must contain an even number of on/off durations")
    if any(not math.isfinite(duration) or duration <= 0 for duration in pattern):
        raise ValueError("Pattern durations must be finite numbers greater than zero")

    return Settings(pin=pin, active_high=active_high, pattern=pattern)


def create_led(pin: int, active_high: bool):
    from gpiozero import LED

    return LED(pin, active_high=active_high)


def run(
    settings: Settings,
    stop_event: threading.Event,
    led_factory: Callable[[int, bool], object] = create_led,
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

    logging.info("Flashing BCM GPIO %s", settings.pin)
    run(settings, stop_event)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
