# RpiFlasher

A small Python program that flashes a Raspberry Pi GPIO LED as a boot/running
indicator. The LED pattern, pin, and polarity are set in `config.ini`.

## Hardware and software

- Raspberry Pi with Raspberry Pi OS (or another Linux distribution supported by
  `gpiozero`)
- An LED and suitable current-limiting resistor wired to a GPIO pin and ground
- Python 3.9 or newer and Raspberry Pi OS GPIO packages

This project uses **BCM GPIO numbering**. The default pin is BCM 17 (physical
header pin 11). Do not connect an LED directly without a current-limiting
resistor.

Install the system Python and GPIO packages on Raspberry Pi OS:

```sh
sudo apt update
sudo apt install python3 python3-gpiozero python3-lgpio
```

RpiFlasher runs directly with `/usr/bin/python3`; it does not create a virtual
environment or install packages with pip. It requires Python 3.9 or newer.

## Configure and install

Clone this repository on the Pi, edit `config.ini` if needed, then run:

```sh
chmod +x install.sh uninstall.sh
./install.sh
```

The installer puts the program and configuration in
`~/.local/share/rpiflasher`, and enables the `rpiflasher.service` systemd
**user** unit. It preserves an existing installed config file; edit that file
and restart the unit to apply changes:

```sh
nano ~/.local/share/rpiflasher/config.ini
systemctl --user restart rpiflasher.service
systemctl --user status rpiflasher.service
```

A user service normally starts when that user logs in. To have it start at boot
before login, enable systemd lingering for the account:

```sh
sudo loginctl enable-linger "$USER"
```

The service needs permission to access GPIO. Use the GPIO group supplied by
your OS if required, then log out and back in so the group membership applies.

## Flash pattern

In `config.ini`, `pattern` is a comma-separated list of durations in seconds.
Values alternate LED-on, LED-off, beginning with LED-on; the whole sequence
repeats. For example:

```ini
pattern = 0.2, 0.8, 0.2, 0.8, 0.2, 4.0
```

This gives two quick flashes, a third quick flash, then a longer pause.
Patterns must have an even number of positive durations. `active_high = false`
can be used for active-low wiring.

## Run manually

With the system GPIO packages installed, run:

```sh
python3 rpi_flasher.py --config config.ini
```

Press Ctrl+C to stop; the LED is turned off during shutdown.

## Uninstall

Run the included script as the same user who installed the service:

```sh
./uninstall.sh
```

It disables the user unit and removes the installed application directory.

## Development tests

```sh
python3 -m unittest discover -s tests
```
