#!/usr/bin/env bash
# Base Ubuntu preparation for private EC2 staging (btcCode Studio).
# Run as root: sudo bash deployment/ec2/install-ubuntu.sh
set -euo pipefail

if [[ "${EUID}" -ne 0 ]]; then
  echo "Run as root (sudo)." >&2
  exit 1
fi

export DEBIAN_FRONTEND=noninteractive
apt-get update -y
apt-get install -y --no-install-recommends \
  ca-certificates curl gnupg lsb-release jq unzip git ufw fail2ban

# Application layout
install -d -m 0755 /opt/btccode
install -d -m 0700 /opt/btccode/backups/mysql
install -d -m 0700 /opt/btccode/secrets

# Optional: restrict SSH (adjust interface/port as needed)
if command -v ufw >/dev/null 2>&1; then
  ufw default deny incoming || true
  ufw default allow outgoing || true
  ufw allow OpenSSH || true
  # Private staging UI — prefer VPN/bastion; open only if required:
  # ufw allow from 10.0.0.0/8 to any port 8080 proto tcp
  echo "UFW rules prepared (not force-enabled). Run: ufw enable"
fi

echo "Ubuntu base packages installed. Next: install-docker.sh"
