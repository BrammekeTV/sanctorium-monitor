# Sanctorium monitor

Grafana dashboard for the Sanctorium Unraid server: CPU, RAM, Intel Arc A310 GPU, storage, network,
Docker containers, Pi-hole and Minecraft servers. One stack, set up from the Unraid web UI.

| Section | What it shows |
|---|---|
| Overview | uptime, CPU temp, CPU, RAM, array %, GPU, network, Pi-hole on/off, MC servers & players |
| CPU | usage, per-mode, per-core, load average, Ryzen Tctl/Tccd temperatures |
| Memory | RAM used/cache/free, top containers by memory |
| GPU (Intel Arc A310) | Quick Sync video engine, render/3D, video enhance, blitter, clock, power, idle %, temperature & fan |
| Storage | used % per array disk & pool, filesystem table, read/write, busy %, SMART health, disk temps, power-on hours |
| Network | live down/up, totals, link speed, per-interface traffic, packets/s, errors & drops, TCP connections, top containers by bandwidth |
| Docker | top containers by CPU and memory, running count |
| Pi-hole | queries, blocked, % blocked, blocklist size, clients, top blocked/permitted domains, top clients, query types, upstreams |
| Minecraft | status, players, version, ping, uptime history, CPU & RAM of the MC containers |

## How it's built

- `grafana/` → image `ghcr.io/brammeketv/sanctorium-monitor-grafana` (Grafana with the dashboard and Prometheus datasource baked in)
- `prometheus/` → image `ghcr.io/brammeketv/sanctorium-monitor-prometheus` (Prometheus with the scrape config baked in)
- GitHub Actions builds both on every push to `main` and once a week (to pick up Grafana/Prometheus updates).
- `docker-compose.yml` runs those two plus the exporters: node-exporter, cAdvisor, smartctl-exporter,
  intel-gpu-exporter, pihole-exporter and mc-monitor. No config files are needed on the server.

## Install on Unraid

1. **Apps** → install **Compose Manager Plus** (search "Compose Manager Plus"; the old "Docker Compose Manager" is deprecated) and **Intel GPU TOP**.
   Check the GPU in the terminal: `intel_gpu_top -L` should list the Arc.
2. **Docker** tab → scroll to **Compose** → **Add New Stack** → name it `sanctorium-monitor`.
3. Click the stack's gear → **Edit Stack**:
   - **Compose File**: paste [`docker-compose.yml`](docker-compose.yml).
   - **ENV File**: paste [`.env.example`](.env.example) and fill in the Grafana password, Pi-hole IP/password and Minecraft servers.
   - Save.
4. Click **Compose Up**. The first run downloads the images (a minute or two).
5. Open `http://<unraid-ip>:3000` and log in as `admin`. The **Sanctorium** dashboard is the home page.
6. Check `http://<unraid-ip>:9090/targets`. Every line should say **UP**.

Data is stored in `/mnt/user/appdata/sanctorium-monitor` (created automatically with Unraid permissions).

### Updating
Docker tab → stack gear → **Update Stack** (pulls new images), or in the terminal:
`docker compose -p sanctorium-monitor pull && docker compose -p sanctorium-monitor up -d`.

## Settings

- **Pi-hole**: `PIHOLE_HOST` is the IP of the Pi-hole web UI. On Pi-hole **v6**, use an *app password*
  (Settings → Expert → Web interface / API → *Configure app password*). On v5, use your login password.
- **Minecraft**: `MC_JAVA_SERVERS` / `MC_BEDROCK_SERVERS` as comma-separated `ip:port`. Use the Unraid IP, not
  `localhost`. No server plugin is needed. The container CPU/RAM panels match names with the
  **MC containers (regex)** box at the top of the dashboard.
- **Intel Arc**: leave `INTEL_GPU_DEVICE` empty (the 5800X has no iGPU). Temperature and fan come from the kernel's
  hwmon sensors. If your Unraid kernel doesn't expose them for the Arc, those panels show "No data".
  Intel's tools don't report VRAM usage.
- **Ports**: Grafana 3000, Prometheus 9090, node-exporter 9100 (host). Change the first two in the ENV file if taken.
- **History**: `PROMETHEUS_RETENTION=30d`.
- **Disks**: smartctl-exporter skips sleeping disks, so it never wakes the array.

## Troubleshooting

| Target down | Fix |
|---|---|
| `node` | node-exporter uses host networking; make sure nothing else uses port 9100. |
| `intel_gpu` | Intel GPU TOP plugin installed? `ls /dev/dri` shows the card? `docker logs intel-gpu-exporter`. |
| `pihole` | Wrong host/port/password: `docker logs pihole-exporter`. |
| `minecraft` | Wrong `ip:port` or `localhost` used: `docker logs mc-monitor`. |
| `smartctl` | Unknown flag on an old image → remove the `--smartctl.powermode-check` line. |

"pull access denied" for `sanctorium-monitor-*` images: the GHCR packages must be **public**
(GitHub → your profile → Packages → package → Package settings → Change visibility → Public).

## Editing the dashboard

The dashboard JSON is generated: edit `tools/build_dashboard.py`, run `python tools/build_dashboard.py`,
commit, push. GitHub rebuilds the Grafana image, then run **Update Stack** on Unraid.
Quick tweaks in the Grafana UI also work (they're saved in Grafana's database), but a pushed version is permanent.

For TPS/MSPT on Paper/Purpur servers, add the UnifiedMetrics plugin and a `minecraft_plugin` job to
`prometheus/prometheus.yml`.
