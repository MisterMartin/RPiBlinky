# RpiFlasher

A small Python program that flashes a Raspberry Pi LED as a boot/running
indicator. By default it uses the Pi's built-in green activity LED, so no wiring
is needed. The LED and pattern are set in `config.ini`.

## Hardware and software

- A Raspberry Pi running Raspberry Pi OS. The program exits with an error on
  other hardware.
- Python 3.9 or newer, run directly as `/usr/bin/python3`. There is no virtual
  environment and nothing is installed with pip.

## Choosing the LED

`pin = auto`, the default, flashes the built-in activity LED. The Linux kernel
knows how that LED is connected on each model, so the same setting works on all
of them. While RpiFlasher runs, the LED does not show SD card activity; that
returns when the program stops.

To use an external LED, wire it with a suitable current-limiting resistor between
a GPIO pin and ground, and set `pin` to its **BCM GPIO number** (0-27). For
example, `pin = 17` is physical header pin 11. Never connect an LED without a
resistor. An external LED also needs the GPIO packages:

```sh
sudo apt update
sudo apt install python3-gpiozero python3-lgpio
```

If the LED is inverted, lit when it should be off, set `active_high = false`. This
works for both the built-in LED and an external one. It defaults to `true`.

## Configure and install

Clone this repository on the Pi, edit `config.ini` if needed, then run:

```sh
sudo ./install.sh
```

The installer enables and starts `rpiflasher.service`, a systemd **system**
service, so the LED starts flashing during boot without anyone logging in. It
installs:

| Path | Contents |
| --- | --- |
| `/usr/local/lib/rpiflasher/rpi_flasher.py` | Program |
| `/etc/rpiflasher/config.ini` | Configuration |
| `/etc/systemd/system/rpiflasher.service` | Service unit |

The service runs as an unprivileged temporary user in the `gpio` group, not as
root.

To change the settings after installing, edit the installed configuration and
restart the service:

```sh
sudo nano /etc/rpiflasher/config.ini
sudo systemctl restart rpiflasher.service
```

To upgrade, pull the latest code and run `sudo ./install.sh` again. It
restarts the service with the new code and keeps the installed configuration,
telling you if that differs from the repository's `config.ini`.

The service never reads the repository's `config.ini`. To replace the installed
configuration with it, run the following, which saves the old one as
`/etc/rpiflasher/config.ini.bak`:

```sh
sudo ./install.sh --replace-config
```

If the LED does not flash, check the service and its log:

```sh
systemctl status rpiflasher.service
journalctl -u rpiflasher.service
```

The service does not retry after a problem such as a configuration error. Fix it,
then restart the service.

## Flash pattern

In `config.ini`, `pattern` is a comma-separated list of durations in seconds.
Values alternate LED-on, LED-off, beginning with LED-on; the whole sequence
repeats. For example:

```ini
pattern = 0.2, 0.8, 0.2, 0.8, 0.2, 4.0
```

This gives three quick flashes, then a longer pause. Patterns must have an even
number of durations, each greater than zero and at most 3600 seconds.

## Run manually

Stop the service if it is running, since only one program should control the LED at
a time, then start the program:

```sh
sudo systemctl stop rpiflasher.service
sudo python3 rpi_flasher.py --config config.ini
```

Controlling the built-in LED needs `sudo`. Press Ctrl+C to stop; the LED is turned
off during shutdown.

## Uninstall

```sh
sudo ./uninstall.sh
```

This removes the service and program but keeps `/etc/rpiflasher`. To delete the
configuration too, run `sudo ./uninstall.sh --purge`.

## Development tests

```sh
python3 -m unittest discover -s tests
```
