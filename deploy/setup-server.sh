#!/usr/bin/env bash
# Idempotent server setup for Ubuntu 20.04+, run by deploy.sh on every deploy (Oracle Cloud Always Free or Google Cloud e2-micro).
# Installs Docker, opens ports 80/443 in the OS firewall, adds swap for small VMs.
set -euo pipefail

if ! command -v docker >/dev/null; then
  # get.docker.com adds Docker's apt repo, then may fail on optional plugins that
  # don't exist for older releases (e.g. Ubuntu 20.04); install the core set directly.
  curl -fsSL https://get.docker.com | sudo sh || \
    sudo DEBIAN_FRONTEND=noninteractive apt-get install -y -qq \
      docker-ce docker-ce-cli containerd.io docker-compose-plugin docker-buildx-plugin
  sudo usermod -aG docker "$USER"
fi

# Oracle's Ubuntu images ship iptables rules that REJECT everything except SSH.
if sudo iptables -L INPUT -n | grep -q "REJECT"; then
  for p in 80 443; do
    sudo iptables -C INPUT -p tcp --dport $p -j ACCEPT 2>/dev/null || sudo iptables -I INPUT 5 -p tcp --dport $p -j ACCEPT
  done
  sudo DEBIAN_FRONTEND=noninteractive apt-get install -y iptables-persistent >/dev/null
  sudo netfilter-persistent save
fi

# Headless Chromium needs headroom on 1 GB VMs.
if [ "$(free -m | awk '/Mem:/ {print $2}')" -lt 4000 ] && [ ! -f /swapfile ]; then
  sudo fallocate -l 2G /swapfile && sudo chmod 600 /swapfile && sudo mkswap /swapfile && sudo swapon /swapfile
  echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab >/dev/null
fi

# Prefer dropping file cache over swapping running programs out: with the default (60) a search pushed
# the website to disk and pages took 5-12 s to load it back.
if [ "$(cat /proc/sys/vm/swappiness)" != "10" ]; then
  echo 'vm.swappiness=10' | sudo tee /etc/sysctl.d/99-swappiness.conf >/dev/null
  sudo sysctl -q -w vm.swappiness=10
fi

# Cap system logs (they otherwise grow to several GB on a small disk).
if [ ! -f /etc/systemd/journald.conf.d/size.conf ]; then
  sudo mkdir -p /etc/systemd/journald.conf.d
  printf '[Journal]\nSystemMaxUse=200M\n' | sudo tee /etc/systemd/journald.conf.d/size.conf >/dev/null
  sudo systemctl restart systemd-journald
fi

sudo timedatectl set-timezone Asia/Kolkata || true
mkdir -p ~/jobagent/data ~/jobagent/data-dev ~/jobagent/src
echo "Server ready."
