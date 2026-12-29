#!/usr/bin/env bash
# ns2mouse installer for Ubuntu (22.04 / 24.04+).
# Creates a venv, installs Python deps, and grants /dev/uinput access
# so the mouse driver can run as your normal user (no sudo per run).
set -euo pipefail

HERE="$(cd "$(dirname "$0")" && pwd)"
RULE_SRC="$HERE/udev/99-ns2mouse.rules"
RULE_DST="/etc/udev/rules.d/99-ns2mouse.rules"

echo "== ns2mouse installer =="

if ! command -v apt-get >/dev/null; then
    echo "This installer targets Ubuntu/Debian (apt). Install python3-venv, bluez manually." >&2
fi

echo "[1/4] Installing system packages (python3-venv, bluez)..."
sudo apt-get update -qq
sudo apt-get install -y python3-venv python3-pip bluez

echo "[2/4] Creating Python venv and installing bleak + evdev..."
python3 -m venv "$HERE/.venv"
"$HERE/.venv/bin/pip" install -U pip -q
"$HERE/.venv/bin/pip" install -r "$HERE/requirements.txt" -q

echo "[3/4] Installing udev rule for /dev/uinput..."
sudo install -m 0644 "$RULE_SRC" "$RULE_DST"
sudo udevadm control --reload-rules
sudo udevadm trigger --name-match=uinput || true
sudo modprobe uinput || true

if ! id -nG "$USER" | grep -qw input; then
    echo "      Adding $USER to the 'input' group..."
    sudo usermod -aG input "$USER"
    echo "      NOTE: log out and back in (or reboot) for the group change to apply."
fi

echo "[4/4] Making sure bluetooth service is running..."
sudo systemctl enable --now bluetooth >/dev/null 2>&1 || true

cat <<EOF

Done. Try it:

  cd "$HERE"
  .venv/bin/python ns2mouse.py scan        # hold SYNC on the Joy-Con 2 rail
  .venv/bin/python ns2mouse.py             # connect and move the cursor

If uinput permission is denied before you re-login, run once with:
  sudo .venv/bin/python ns2mouse.py

Optional: install the systemd user service (auto-start at login):
  mkdir -p ~/.config/systemd/user
  sed "s|@INSTALL_DIR@|$HERE|g" systemd/ns2mouse.service > ~/.config/systemd/user/ns2mouse.service
  systemctl --user daemon-reload
  systemctl --user enable --now ns2mouse
EOF
