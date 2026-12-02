# Sanctorium monitor

All-in-one monitoring container for the Sanctorium Unraid server. One container runs Grafana, Prometheus and every
exporter, so there's no Compose plugin and nothing to copy to the server.

Two dashboards:
- **Sanctorium – Overview** (home page): everything on one screen – CPU, temps, RAM, GPU, disks, containers,
  Minecraft (status, players, TPS, memory, CPU) and network.
- **Sanctorium – Details**: every metric, section by section (link in the top-left of the overview).

| Section | What it shows |
|---|---|
| Details: overview row | uptime, CPU temp, CPU, RAM, array %, GPU, network, running containers, MC servers & players |
| CPU | usage, per-mode, per-core, load average, Ryzen Tctl/Tccd temperatures, motherboard fan speeds |
| Memory | RAM used/cache/free, top containers by memory |
| GPU (Intel Arc A310) | Quick Sync video engine, render/3D, video enhance, blitter, clock, power, idle %, temperature & fan |
| Storage | used % per array disk & pool, filesystem table, read/write, busy %, SMART health, disk temps, power-on hours |
| Network | live down/up, totals, link speed, per-interface traffic, packets/s, errors & drops, TCP connections, top containers by bandwidth |
| Docker | top containers by CPU and memory, running count |
| Minecraft | status, players, version, ping, TPS, tick time (MSPT), memory & CPU per server, uptime history; with the metrics mod also entities by type, loaded chunks, tick time per dimension, JVM heap, GC time, who's online |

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
   - **Minecraft Java servers**: e.g. `192.168.1.10:25565,192.168.1.10:25566` (LAN IP, not `localhost`)
   - **Minecraft metrics mod ports**: `gameport:metricsport` per server, e.g. `25565:19565,25566:19566` (see below)
   - **Minecraft RCON** (optional TPS fallback without the mod): `gameport:rconport:password` per server, e.g. `25565:25575:secret1,25566:25576:secret2`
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
- **Minecraft metrics mod (recommended)**: install the server-side *Prometheus Exporter* mod. It's only needed on the
  server, not on players' clients.
  - NeoForge / Fabric / Forge up to 1.21.8: [cpburnz build on CurseForge](https://www.curseforge.com/minecraft/mc-mods/prometheus-exporter)
  - Minecraft 26.x (Fabric needs Fabric API): [drewburr continuation](https://github.com/drewburr/minecraft-prometheus-exporter/releases)

  Give each server its own port in the mod config (`listen_port` in `prometheus_exporter-server.toml` for cpburnz,
  `web.listen_port` in `config/prometheus_exporter.properties` for drewburr), e.g. 19565 and 19566. Expose those ports
  from the Crafty container, then set **Minecraft metrics mod ports**. TPS = ticks completed per second, MSPT from the
  tick-time histogram.
- **Minecraft TPS without mods (fallback)**: enable RCON in `server.properties` (`enable-rcon=true`, `rcon.port`,
  `rcon.password`) and set **Minecraft RCON**. Uses the vanilla `/tick query` command (1.20.3+).
- **Minecraft memory/CPU** is read from the Java process listening on each game port, so it works per server even when
  several servers share one Crafty/Pterodactyl/AMP container.
- **Troubleshooting:** `http://<unraid-ip>:9090/targets` shows which collectors are UP. The container log
  (Docker tab → container icon → Logs) shows every component's output.

## CPU temperature sensor

The CPU temp gauge uses one sensor, set with **CPU temperature sensor** (`CPU_TEMP_SENSOR`, format `chip:sensor`).
Empty = `k10temp` (Ryzen Tctl). On Gigabyte boards the `gigabyte_wmi` chip usually matches the BIOS reading better.
To find the right sensor, check the container log at startup (lines like
`INFO: sensors gigabyte_wmi: temp1=34C temp2=41C temp3=48C ...`) and pick the one that matches the CPU temperature
in the BIOS or Unraid's dashboard, e.g. `gigabyte_wmi:temp3`. If that sensor disappears, it falls back to k10temp.

## Fan speed & fan control

Fan RPMs come from the motherboard's sensor chip. If the **Fan speeds** panel is empty, load the driver:
Settings → System Temperature (Dynamix System Temperature plugin) → **Detect** → **Load drivers**.

Fan names come from **Fan names** (`FAN_NAMES`, e.g. `fan1=CPU fan,fan2=System fan 1,fan3=System fan 2`, the
default). Headers without a name show as `fan4`, … To check which header is which, run `fans.sh full pwmN` and watch
which fan speeds up.

`tools/fans.sh` runs on the Unraid host (not in the container) and can force the fans to 100 %:

```bash
mkdir -p /boot/config/sanctorium
wget -qO /boot/config/sanctorium/fans.sh https://raw.githubusercontent.com/BrammekeTV/sanctorium-monitor/main/tools/fans.sh

bash /boot/config/sanctorium/fans.sh status       # mode, duty % and rpm per fan header
bash /boot/config/sanctorium/fans.sh full         # all motherboard fans to 100 %
bash /boot/config/sanctorium/fans.sh full pwm1    # only one header (pwm1 is usually CPU_FAN)
bash /boot/config/sanctorium/fans.sh auto         # restore the previous (BIOS / SmartFan) settings
```

GPU fans are never touched. Manual settings reset on reboot. If Dynamix Auto Fan Control is installed, disable it
first or it will set the fans back. With the **User Scripts** plugin you can make "Fans 100 %" and "Fans auto"
buttons that run these commands.

## Editing the dashboard

The dashboard JSON is generated: edit `tools/build_dashboard.py`, run `python tools/build_dashboard.py`, commit and
push. GitHub rebuilds the image, then update the container on Unraid.
