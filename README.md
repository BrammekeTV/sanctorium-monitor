# Sanctorium monitor

All-in-one monitoring container for the Sanctorium Unraid server. One container runs Grafana, Prometheus and every
exporter, so there's no Compose plugin and nothing to copy to the server.

Two dashboards:
- **Sanctorium – Overview** (home page): everything on one screen – CPU, temps, RAM, GPU, disks, containers,
  Minecraft (status, players, TPS, memory, CPU), Pi-hole and network.
- **Sanctorium – Details**: every metric, section by section (link in the top-left of the overview).

| Section | What it shows |
|---|---|
| Details: overview row | uptime, CPU temp, CPU, RAM, array %, GPU, network, Pi-hole on/off, MC servers & players |
| CPU | usage, per-mode, per-core, load average, Ryzen Tctl/Tccd temperatures |
| Memory | RAM used/cache/free, top containers by memory |
| GPU (Intel Arc A310) | Quick Sync video engine, render/3D, video enhance, blitter, clock, power, idle %, temperature & fan |
| Storage | used % per array disk & pool, filesystem table, read/write, busy %, SMART health, disk temps, power-on hours |
| Network | live down/up, totals, link speed, per-interface traffic, packets/s, errors & drops, TCP connections, top containers by bandwidth |
| Docker | top containers by CPU and memory, running count |
| Pi-hole | queries, blocked, % blocked, blocklist size, clients, top blocked/permitted domains, top clients, query types, upstreams |
| Minecraft | status, players, version, ping, TPS, tick time (MSPT), memory & CPU per server, uptime history |

Image: `ghcr.io/brammeketv/sanctorium-monitor:latest`

## Install on Unraid

1. **Apps** → install **Intel GPU TOP** (Arc driver + `intel_gpu_top`).
2. Open the Unraid **Terminal** and download the template:
   ```bash
   wget -O /boot/config/plugins/dockerMan/templates-user/my-sanctorium-monitor.xml \
     https://raw.githubusercontent.com/BrammekeTV/sanctorium-monitor/main/unraid/sanctorium-monitor.xml
   ```
3. **Docker** tab → **Add Container** → **Template** dropdown → pick **sanctorium-monitor** (under *User templates*).
4. Fill in:
   - **Grafana admin password**
   - **Pi-hole host** + **Pi-hole password** (Pi-hole v6: app password from Settings → Expert → Web interface / API)
   - **Minecraft Java servers**: e.g. `192.168.1.10:25565,192.168.1.10:25566` (LAN IP, not `localhost`)
   - **Minecraft RCON** (for TPS): `gameport:rconport:password` per server, e.g. `25565:25575:secret1,25566:25576:secret2`
   - **Minecraft Bedrock servers**: leave empty if none
5. **Apply**. Then click the container icon → **WebUI** (or go to `http://<unraid-ip>:3000`) and log in as `admin`.

Updating: Docker tab → **Check for Updates** → **Update**. GitHub rebuilds the image on every push and once a week.

## What's inside

| Component | Purpose | Listens on |
|---|---|---|
| Grafana | dashboard | `:3000` (`GRAFANA_PORT`) |
| Prometheus | stores history (30 days by default) | `:9090` (`PROMETHEUS_PORT`) |
| node-exporter | CPU, RAM, disks, network, temps | 127.0.0.1:39100 |
| cAdvisor | per-container CPU / RAM / network | 127.0.0.1:39101 |
| smartctl-exporter | SMART health & disk temps (doesn't wake sleeping disks) | 127.0.0.1:39102 |
| intel-gpu-exporter | Arc engine load, clock, power (`intel_gpu_top`) | 127.0.0.1:39103 |
| pihole-exporter | Pi-hole stats (only if `PIHOLE_HOST` is set) | 127.0.0.1:39104 |
| mc-monitor | Minecraft status pings (only if servers are set) | :39105 |
| mc-extra-exporter | per-server memory/CPU (Java process on each game port) + TPS over RCON | 127.0.0.1:39106 |

The container runs with host networking (so it sees the real network interfaces), privileged (SMART and GPU access)
and `--pid=host`. The host's `/mnt` is mounted read-only at `/rootfs/mnt` and `/var/run` (Docker + containerd
sockets) at `/hostrun`. Data lives in `/mnt/user/appdata/sanctorium-monitor`.

## Notes

- **Grafana admin password** is only applied when Grafana first creates its database. To change it later, do it in
  Grafana (or delete `appdata/sanctorium-monitor/grafana`).
- **Arc temperature / fan** come from the kernel's hwmon sensors. The i915 driver doesn't expose a GPU temperature for
  Arc cards on most kernels, so that panel may stay empty; the container log says which sensors your kernel has.
  Intel's tools don't report VRAM usage.
- **Minecraft TPS without plugins/mods**: enable RCON in each server's `server.properties`
  (`enable-rcon=true`, `rcon.port=25575`, `rcon.password=...`; in Crafty: server → Config → server.properties), restart
  the server, and fill in **Minecraft RCON**. TPS comes from the vanilla `/tick query` command (Minecraft 1.20.3+,
  also on modded servers); older Forge/NeoForge servers fall back to `forge tps` / `neoforge tps`.
- **Minecraft memory/CPU** is read from the Java process listening on each game port, so it works per server even when
  several servers share one Crafty/Pterodactyl/AMP container.
- **Pi-hole shows no data?** The container runs on the host network. If Pi-hole is a container on Unraid with its own
  IP (br0/custom network), Unraid blocks host → container traffic by default: Settings → Docker → stop Docker →
  **Host access to custom networks: Enabled** → Apply → start Docker. The container log warns when Pi-hole is unreachable.
- **Troubleshooting:** `http://<unraid-ip>:9090/targets` shows which collectors are UP. The container log
  (Docker tab → container icon → Logs) shows every component's output.

## Editing the dashboard

The dashboard JSON is generated: edit `tools/build_dashboard.py`, run `python tools/build_dashboard.py`, commit and
push. GitHub rebuilds the image, then update the container on Unraid.
