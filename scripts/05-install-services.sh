#!/bin/bash
# Step 5: install llama-server as a systemd service (pick a model) plus the fan curve.
#   ./05-install-services.sh bonsai     # Ternary-Bonsai-2-9B (best coding)
#   ./05-install-services.sh qwen3      # Qwen3-1.7B (fastest)
# Generates an API key in /etc/llama-server.env (mode 600) if none exists.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
MODEL="${1:-bonsai}"
case "$MODEL" in
  bonsai) UNIT="$HERE/../systemd/llama-server-bonsai.service" ;;
  qwen3)  UNIT="$HERE/../systemd/llama-server-qwen3.service" ;;
  *) echo "usage: $0 bonsai|qwen3" >&2; exit 1 ;;
esac

if [ ! -s /etc/llama-server.env ]; then
  umask 077
  printf 'LLAMA_API_KEY=%s\n' "$(openssl rand -hex 24)" > /etc/llama-server.env
  echo "New API key written to /etc/llama-server.env (store it in your password manager)."
fi

install -m 644 "$UNIT" /etc/systemd/system/llama-server.service
install -m 755 "$HERE/fan/ps4-fan-curve.sh" /usr/local/sbin/ps4-fan-curve.sh
install -m 644 "$HERE/../systemd/ps4-fan-curve.service" /etc/systemd/system/ps4-fan-curve.service
systemctl daemon-reload
sync; echo 3 > /proc/sys/vm/drop_caches          # return cached GPU (TTM) pages before loading
systemctl enable --now llama-server
systemctl enable --now ps4-fan-curve              # WantedBy/BindsTo llama-server
for i in $(seq 90); do curl -s -m 3 localhost:8080/health | grep -q ok && break; sleep 2; done
systemctl is-active llama-server ps4-fan-curve
curl -s localhost:8080/health; echo
echo "GTT used: $(( $(cat /sys/class/drm/card0/device/mem_info_gtt_used) / 1048576 )) MiB"
