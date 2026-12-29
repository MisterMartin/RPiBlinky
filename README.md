# RpiFlasher

Flashes a Raspberry Pi's built-in green LED in a repeating pattern, so you can
see at a glance that the Pi has booted and is running. It works without any
wiring, starts at boot, and can flash an external LED instead.

## Quick start

You need a Raspberry Pi running Raspberry Pi OS with Python 3.9 or newer. On the
Pi:

```sh
git clone https://github.com/MisterMartin/RPiFlasher.git
cd RPiFlasher
sudo ./install.sh
```

The LED starts flashing within a few seconds: short, long, short, then a pause.
It will also start at every boot, without anyone logging in.

## Change the settings

Edit the installed configuration, then restart the service:

```sh
sudo nano /etc/rpiflasher/config.ini
sudo systemctl restart rpiflasher.service
```

**Edit the file in `/etc/rpiflasher`, not the `config.ini` in this repository.**
The service never reads the repository's copy, which is only the starting point
for a first install.

| Setting | Default | Meaning |
| --- | --- | --- |
| `pin` | `auto` | `auto` for the built-in LED, or a BCM GPIO number (0-27) for an external one |
| `active_high` | `true` | Set to `false` if the LED is lit when it should be off |
| `pattern` | see below | How long the LED is on and off, in seconds |

### Flash pattern

`pattern` lists durations that alternate **on, off, on, off**, always starting
with on. The whole list repeats. It needs an even number of values, each greater
than 0 and at most 3600.

| Pattern | Result |
| --- | --- |
| `0.1, 0.1, 0.5, 0.1, 0.1, 0.5` | Short, long, short, then a pause (default) |
| `0.1, 0.1, 0.1, 0.1, 0.1, 2.0` | Three quick flashes, then a 2-second pause |
| `1, 1` | Steady blink, one second on and one second off |

### Built-in LED

With `pin = auto`, the program asks Linux for the activity LED, so the same
setting works across Pi models. The LED stops showing SD card activity while
RpiFlasher runs, and goes back to it when the program stops.

### External LED

1. Connect the LED and a current-limiting resistor in series between a GPIO pin
   and ground. Never connect an LED without a resistor.
2. Install the GPIO packages:

   ```sh
   sudo apt update
   sudo apt install python3-gpiozero python3-lgpio
   ```

3. Set `pin` to the **BCM GPIO number**, not the physical pin number. For
   example, `pin = 17` is physical pin 11.
4. Restart the service.

## Upgrade

```sh
cd RPiFlasher
git pull
sudo ./install.sh
```

This keeps your installed configuration and tells you if it differs from the
repository's `config.ini`. To use the repository's version instead, run:

```sh
sudo ./install.sh --replace-config
```

Your old configuration is saved as `/etc/rpiflasher/config.ini.bak`.

## Troubleshooting

Start with the service's status and log:

```sh
systemctl status rpiflasher.service
journalctl -u rpiflasher.service -n 20
```

| Problem | What to do |
| --- | --- |
| A new pattern has no effect | Check that you edited `/etc/rpiflasher/config.ini` and restarted the service |
| The LED is on when it should be off | Check that `pattern` starts with an *on* time. If it does, set `active_high = false` |
| `Invalid LED configuration` or another settings error | Fix the setting named in the log, then restart the service. It does not retry by itself |
| `No built-in activity LED found` | Run `ls /sys/class/leds`. The program looks for `ACT` or `led0` |
| `This is not a Raspberry Pi` | The program only runs on a Raspberry Pi |

## Uninstall

```sh
sudo ./uninstall.sh
```

This keeps your configuration in `/etc/rpiflasher`. To delete that too, run
`sudo ./uninstall.sh --purge`.

## How it works

`rpiflasher.service` is a systemd system service. The program runs as a
temporary unprivileged user in the `gpio` group, not as root. A short root step
at startup gives that group control of the built-in LED.

| Installed path | Contents |
| --- | --- |
| `/usr/local/lib/rpiflasher/rpi_flasher.py` | Program |
| `/etc/rpiflasher/config.ini` | Configuration |
| `/etc/systemd/system/rpiflasher.service` | Service definition |

## Development

To run the program directly on a Pi with the repository's `config.ini`, stop the
service first so that they don't both control the LED:

```sh
sudo systemctl stop rpiflasher.service
sudo python3 rpi_flasher.py --config config.ini
```

Press Ctrl+C to stop, then start the service again with
`sudo systemctl start rpiflasher.service`.

The tests run on any computer with Python 3.9 or newer:

```sh
python3 -m unittest discover -s tests
```

## License

[MIT](LICENSE)
