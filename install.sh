#!/bin/sh
set -eu

SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
APP_DIR=/usr/local/lib/rpiflasher
CONFIG_DIR=/etc/rpiflasher
SERVICE_FILE=/etc/systemd/system/rpiflasher.service
PYTHON=/usr/bin/python3

if [ "$(id -u)" -ne 0 ]; then
    echo "Run this script as root: sudo ./install.sh" >&2
    exit 1
fi
if ! grep -aq '^Raspberry Pi' /proc/device-tree/model 2>/dev/null; then
    echo "This is not a Raspberry Pi." >&2
    exit 1
fi
if [ ! -x "$PYTHON" ]; then
    echo "$PYTHON is required. Install Python 3.9 or newer and try again." >&2
    exit 1
fi
if ! "$PYTHON" -c 'import sys; raise SystemExit(sys.version_info < (3, 9))'; then
    echo "Python 3.9 or newer is required." >&2
    exit 1
fi
if ! "$PYTHON" -c 'import gpiozero, lgpio' >/dev/null 2>&1; then
    echo "Note: an external LED needs the GPIO packages. The built-in LED does not."
    echo "  sudo apt install python3-gpiozero python3-lgpio"
fi
command -v systemctl >/dev/null 2>&1 || {
    echo "systemctl is required to install the service." >&2
    exit 1
}
if ! getent group gpio >/dev/null; then
    echo "The 'gpio' group is missing. Raspberry Pi OS normally provides it." >&2
    exit 1
fi

# Earlier versions installed a user service, which would hold the GPIO pin.
if [ -n "${SUDO_USER:-}" ]; then
    USER_HOME=$(getent passwd "$SUDO_USER" | cut -d: -f6)
    if [ -f "$USER_HOME/.config/systemd/user/rpiflasher.service" ]; then
        echo "An older RpiFlasher user service is installed. Remove it first, without sudo:" >&2
        echo "  systemctl --user disable --now rpiflasher.service" >&2
        echo "  rm ~/.config/systemd/user/rpiflasher.service" >&2
        echo "Its settings remain in ~/.local/share/rpiflasher/config.ini." >&2
        exit 1
    fi
fi

install -d -m 755 "$APP_DIR" "$CONFIG_DIR"
install -m 644 "$SCRIPT_DIR/rpi_flasher.py" "$APP_DIR/rpi_flasher.py"
if [ ! -f "$CONFIG_DIR/config.ini" ]; then
    install -m 644 "$SCRIPT_DIR/config.ini" "$CONFIG_DIR/config.ini"
fi
install -m 644 "$SCRIPT_DIR/rpiflasher.service" "$SERVICE_FILE"

systemctl daemon-reload
systemctl enable rpiflasher.service
# Restart rather than start, so that an upgrade loads the new code.
systemctl restart rpiflasher.service

# systemd reports a successful start before the program has read its settings.
sleep 3
if ! systemctl is-active --quiet rpiflasher.service; then
    echo "RpiFlasher was installed but is not running. Check the log with:" >&2
    echo "  journalctl -u rpiflasher.service" >&2
    exit 1
fi

echo "RpiFlasher installed and started. It will also start at boot."
echo "Edit $CONFIG_DIR/config.ini to change the LED or flash pattern, then run:"
echo "  sudo systemctl restart rpiflasher.service"
