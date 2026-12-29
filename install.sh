#!/bin/sh
set -eu

SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
if [ -z "${HOME:-}" ]; then
    echo "HOME must be set to your user home directory." >&2
    exit 1
fi
APP_DIR="$HOME/.local/share/rpiflasher"
SERVICE_DIR="$HOME/.config/systemd/user"
SERVICE_FILE="$SERVICE_DIR/rpiflasher.service"
PYTHON=/usr/bin/python3

if [ ! -x "$PYTHON" ]; then
    echo "$PYTHON is required. Install Python 3.9 or newer and try again." >&2
    exit 1
fi
if ! "$PYTHON" -c 'import sys; raise SystemExit(sys.version_info < (3, 9))'; then
    echo "Python 3.9 or newer is required." >&2
    exit 1
fi
if ! "$PYTHON" -c 'import gpiozero, lgpio' >/dev/null 2>&1; then
    echo "Raspberry Pi GPIO packages are missing. Install them with:" >&2
    echo "  sudo apt install python3-gpiozero python3-lgpio" >&2
    exit 1
fi
command -v systemctl >/dev/null 2>&1 || {
    echo "systemctl is required to install the user service." >&2
    exit 1
}

mkdir -p "$APP_DIR" "$SERVICE_DIR"
cp "$SCRIPT_DIR/rpi_flasher.py" "$APP_DIR/rpi_flasher.py"
if [ ! -f "$APP_DIR/config.ini" ]; then
    cp "$SCRIPT_DIR/config.ini" "$APP_DIR/config.ini"
fi

cp "$SCRIPT_DIR/rpiflasher.service" "$SERVICE_FILE"

systemctl --user daemon-reload
systemctl --user enable --now rpiflasher.service

echo "RpiFlasher installed and started."
echo "Edit $APP_DIR/config.ini to change the GPIO pin or flash pattern, then run:"
echo "  systemctl --user restart rpiflasher.service"
echo "For operation before login, enable lingering for this account (usually requires sudo):"
echo "  sudo loginctl enable-linger \"$USER\""
