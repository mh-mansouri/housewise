#!/bin/sh
# Install or update the serial bridge on a Raspberry Pi that runs the broker. Run from the repo folder on your computer:
#   tar -cf - protocol firmware/uno-serial/bridge firmware/uno-serial/deploy | ssh <pi> 'rm -rf /tmp/hw-serial; mkdir /tmp/hw-serial && tar -xf - -C /tmp/hw-serial && sh /tmp/hw-serial/firmware/uno-serial/deploy/install_pi.sh uno-desk'
# Safe to run again: the board's broker password is made once on the Pi, and never printed or copied.
set -eu
DEV=${1:?name of the board, the HW_ID in platformio.ini}
SRC=${SRC:-/tmp/hw-serial}
DST=/opt/housewise

sudo install -d -m 755 -o housewise -g housewise "$DST" "$DST/serial" "$DST/housewise" "$DST/housewise/firmware" "$DST/housewise/firmware/uno-serial"
sudo rm -rf "$DST/housewise/firmware/uno-serial/bridge"
sudo cp -r "$SRC/firmware/uno-serial/bridge" "$DST/housewise/firmware/uno-serial/"
[ -d "$DST/housewise/protocol" ] || sudo cp -r "$SRC/protocol" "$DST/housewise/"
sudo chown -R housewise:housewise "$DST/housewise" "$DST/serial"
[ -x "$DST/serial/.venv/bin/python" ] || sudo -u housewise python3 -m venv "$DST/serial/.venv"
sudo -u housewise "$DST/serial/.venv/bin/pip" -q install -r "$DST/housewise/firmware/uno-serial/bridge/requirements.txt"

# The board's broker login: its name + a random password, kept in /etc/housewise/uno.env (root:housewise 640)
sudo install -d -m 750 -o root -g housewise /etc/housewise
if ! sudo grep -qs "^HW_MQTT_USER=$DEV$" /etc/housewise/uno.env; then
  PW=$(head -c 32 /dev/urandom | base64 | tr -dc 'A-Za-z0-9' | cut -c1-28)
  sudo mosquitto_passwd -b /etc/mosquitto/passwd "$DEV" "$PW"
  printf 'HW_MQTT_USER=%s\nHW_MQTT_PASS=%s\n' "$DEV" "$PW" | sudo tee /etc/housewise/uno.env >/dev/null
  unset PW
  sudo chown root:housewise /etc/housewise/uno.env && sudo chmod 640 /etc/housewise/uno.env
  sudo chown root:mosquitto /etc/mosquitto/passwd && sudo chmod 640 /etc/mosquitto/passwd
  sudo systemctl reload mosquitto
fi

sudo cp "$SRC/firmware/uno-serial/deploy/housewise-serial.service" /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable housewise-serial >/dev/null 2>&1
sudo systemctl restart housewise-serial
sleep 3
systemctl is-active housewise-serial
journalctl -u housewise-serial -n 3 --no-pager -o cat
