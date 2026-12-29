#!/bin/sh
set -eu

APP_DIR=/usr/local/lib/rpiflasher
CONFIG_DIR=/etc/rpiflasher
SERVICE_FILE=/etc/systemd/system/rpiflasher.service

PURGE=false
case "${1:-}" in
    "") ;;
    --purge) PURGE=true ;;
    *)
        echo "Usage: sudo ./uninstall.sh [--purge]" >&2
        exit 2
        ;;
esac

if [ "$(id -u)" -ne 0 ]; then
    echo "Run this script as root: sudo ./uninstall.sh" >&2
    exit 1
fi

if [ -f "$SERVICE_FILE" ]; then
    systemctl disable --now rpiflasher.service ||
        echo "Warning: could not stop or disable the service; removing it anyway." >&2
    rm -f -- "$SERVICE_FILE"
    systemctl daemon-reload || echo "Warning: could not reload systemd." >&2
fi

rm -rf -- "$APP_DIR"

if [ "$PURGE" = true ]; then
    rm -rf -- "$CONFIG_DIR"
elif [ -d "$CONFIG_DIR" ]; then
    echo "Kept your configuration in $CONFIG_DIR. Use --purge to remove it."
fi

echo "RpiFlasher uninstalled."
