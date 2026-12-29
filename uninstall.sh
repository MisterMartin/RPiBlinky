#!/bin/sh
set -eu

if [ -z "${HOME:-}" ]; then
    echo "HOME must be set to your user home directory." >&2
    exit 1
fi
APP_DIR="$HOME/.local/share/rpiflasher"
SERVICE_FILE="$HOME/.config/systemd/user/rpiflasher.service"

if [ -f "$SERVICE_FILE" ]; then
    systemctl --user disable --now rpiflasher.service
    rm -- "$SERVICE_FILE"
    systemctl --user daemon-reload
fi

if [ -d "$APP_DIR" ]; then
    rm -rf -- "$APP_DIR"
fi

echo "RpiFlasher uninstalled."
