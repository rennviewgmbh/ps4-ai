# 06 — Server, fan curve and clients

Script: [`scripts/05-install-services.sh`](../scripts/05-install-services.sh)

```bash
sudo bash scripts/05-install-services.sh bonsai   # Ternary-Bonsai-2-9B (best coding)
sudo bash scripts/05-install-services.sh qwen3    # Qwen3-1.7B (fastest)
```

## llama-server unit

Units: [`systemd/llama-server-bonsai.service`](../systemd/llama-server-bonsai.service),
[`systemd/llama-server-qwen3.service`](../systemd/llama-server-qwen3.service),
[`systemd/llama-server-cpu.service`](../systemd/llama-server-cpu.service) (reference only).

- OpenAI-compatible API, plus llama.cpp's built-in chat page, on port 8080: `http://<PS4_IP>:8080`.
- `--api-key ${LLAMA_API_KEY}` from `/etc/llama-server.env` (mode 600; see
  [`systemd/llama-server.env.example`](../systemd/llama-server.env.example)). Requests without
  the key get HTTP 401.
- `-np 1`: one slot, so the whole 64K context belongs to it.
- Hardening: `DynamicUser`, `ProtectSystem=strict`, `ProtectHome`, `PrivateTmp`,
  `NoNewPrivileges`; `SupplementaryGroups=render video` for `/dev/dri/renderD128`.
- `StartLimitBurst=3` in `[Unit]` stops an OOM restart loop.
- No `MemoryMax` on GPU units: GPU (GTT) pages are kernel allocations, not charged to the cgroup.

Test it:

```bash
curl -s http://<PS4_IP>:8080/v1/chat/completions \
  -H "Authorization: Bearer $LLAMA_API_KEY" -H "Content-Type: application/json" \
  -d '{"model":"bonsai-2-9b","messages":[{"role":"user","content":"What is 17*23?"}],
       "chat_template_kwargs":{"enable_thinking":false}}'
```

Keep the API on a trusted LAN. Don't port-forward it.

## Fan curve

Script: [`scripts/fan/ps4-fan-curve.sh`](../scripts/fan/ps4-fan-curve.sh) · unit:
[`systemd/ps4-fan-curve.service`](../systemd/ps4-fan-curve.service)

The PS4 southbridge drives the fan to hold the APU at a **target temperature**
(`/sys/devices/platform/ps4-fan/hwmon/hwmon*/temp1_crit`, 20–85 °C, default 75 °C). Setting the
target below the current temperature runs the fan faster; there is no direct PWM control.
The controller polls every 5 s and picks a level with hysteresis and a 30 s minimum hold:

| APU temperature | Fan target | Effect |
|---|---|---|
| ≥ 72 °C | 45 °C | full speed |
| ≥ 64 °C (or ≤ 66 °C coming down from full) | 62 °C | medium |
| ≤ 58 °C | 75 °C | quiet (default) |
| unreadable | 45 °C | fail-safe full speed |

The unit is `BindsTo=` and `WantedBy=llama-server.service`, so it starts, stops and restarts
with the server, and restores 75 °C when it stops. Logic test without hardware:

```bash
bash scripts/fan/test-local.sh     # simulated temperatures and a fake sysfs file
journalctl -u ps4-fan-curve -f     # live level changes on the console
```

Observed: under sustained generation the medium level held the APU at 61–62 °C. A flat 45 °C
target (always full speed) cooled it from 70 to 53 °C in 90 s, but it's loud.

## Clients

Any OpenAI-compatible client works: base URL `http://<PS4_IP>:8080/v1`, model name = the
server's `--alias`, API key = `LLAMA_API_KEY`.

### Hermes Agent

Hermes requires ≥ 64K context, hence the server settings above. Add a provider with
`hermes config set` (the key lives in Hermes's `.env`, never in `config.yaml`):

```bash
echo 'PS4_LLAMA_API_KEY=<key>' >> ~/.hermes/.env
hermes config set providers.ps4.name "PS4 Pro (LAN)"
hermes config set providers.ps4.api http://<PS4_IP>:8080/v1
hermes config set providers.ps4.key_env PS4_LLAMA_API_KEY
hermes config set providers.ps4.transport chat_completions
hermes config set providers.ps4.default_model bonsai-2-9b
hermes config set providers.ps4.models '["bonsai-2-9b"]'
hermes config set providers.ps4.context_length 65536
hermes config set providers.ps4.discover_models false
hermes config set providers.ps4.request_timeout_seconds 1800   # first turn reads ~15K tokens
hermes config set providers.ps4.stale_timeout_seconds 1800
```

The first agent turn reads Hermes's ~15K-token system prompt: **125 s** on Qwen3-1.7B (GPU),
estimated ~3.5 min on Bonsai-2-9B. Later turns reuse the cached prefix. Small models don't
use agent tools reliably; review anything they want to execute.
