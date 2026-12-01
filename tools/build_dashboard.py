"""Generates grafana/dashboards/sanctorium.json.

Edit panels here, then run:  python tools/build_dashboard.py
"""
import json, os, sys

DS = {"type": "prometheus", "uid": "prometheus"}
panels = []
_id = [0]
y = [0]


def nid():
    _id[0] += 1
    return _id[0]


def tgt(expr, legend="", instant=False, fmt=None, ref=None):
    t = {"datasource": DS, "expr": expr, "legendFormat": legend or "__auto", "refId": ref or "A"}
    if instant:
        t["instant"] = True
        t["range"] = False
    if fmt:
        t["format"] = fmt
    return t


def targets(*ts):
    out = []
    for i, t in enumerate(ts):
        t["refId"] = chr(65 + i)
        out.append(t)
    return out


def row(title):
    panels.append({"type": "row", "title": title, "id": nid(), "collapsed": False,
                   "gridPos": {"h": 1, "w": 24, "x": 0, "y": y[0]}, "panels": []})
    y[0] += 1


def thresholds(steps):
    return {"mode": "absolute", "steps": [{"color": c, "value": v} for v, c in steps]}


GYR = [(None, "green"), (70, "yellow"), (90, "red")]
TEMP = [(None, "green"), (65, "yellow"), (80, "red")]
DISKTEMP = [(None, "green"), (45, "yellow"), (55, "red")]


def stat(title, ts, x, w, h=4, unit="none", steps=None, decimals=None, mappings=None,
         color_mode="value", graph=True, desc=None):
    p = {"type": "stat", "title": title, "id": nid(), "datasource": DS,
         "gridPos": {"h": h, "w": w, "x": x, "y": y[0]}, "targets": ts,
         "fieldConfig": {"defaults": {"unit": unit, "thresholds": thresholds(steps or [(None, "green")]),
                                      "color": {"mode": "thresholds"}, "mappings": mappings or []},
                         "overrides": []},
         "options": {"reduceOptions": {"calcs": ["lastNotNull"], "fields": "", "values": False},
                     "colorMode": color_mode, "graphMode": "area" if graph else "none",
                     "textMode": "auto", "justifyMode": "auto", "orientation": "auto"}}
    if decimals is not None:
        p["fieldConfig"]["defaults"]["decimals"] = decimals
    if desc:
        p["description"] = desc
    panels.append(p)


def gauge(title, ts, x, w, h=6, unit="percent", steps=None, mn=0, mx=100):
    panels.append({"type": "gauge", "title": title, "id": nid(), "datasource": DS,
                   "gridPos": {"h": h, "w": w, "x": x, "y": y[0]}, "targets": ts,
                   "fieldConfig": {"defaults": {"unit": unit, "min": mn, "max": mx,
                                                "thresholds": thresholds(steps or GYR),
                                                "color": {"mode": "thresholds"}}, "overrides": []},
                   "options": {"reduceOptions": {"calcs": ["lastNotNull"], "fields": "", "values": False},
                               "showThresholdLabels": False, "showThresholdMarkers": True}})


def ts_panel(title, ts, x, w, h=8, unit="none", stack=False, fill=10, mn=None, mx=None,
             overrides=None, desc=None, legend_calcs=("mean", "max", "lastNotNull")):
    d = {"unit": unit, "color": {"mode": "palette-classic"},
         "custom": {"drawStyle": "line", "lineWidth": 1, "fillOpacity": fill, "showPoints": "never",
                    "spanNulls": True, "gradientMode": "opacity",
                    "stacking": {"mode": "normal" if stack else "none", "group": "A"}}}
    if mn is not None:
        d["min"] = mn
    if mx is not None:
        d["max"] = mx
    p = {"type": "timeseries", "title": title, "id": nid(), "datasource": DS,
         "gridPos": {"h": h, "w": w, "x": x, "y": y[0]}, "targets": ts,
         "fieldConfig": {"defaults": d, "overrides": overrides or []},
         "options": {"tooltip": {"mode": "multi", "sort": "desc"},
                     "legend": {"displayMode": "table", "placement": "bottom",
                                "calcs": list(legend_calcs), "sortBy": "Mean", "sortDesc": True}}}
    if desc:
        p["description"] = desc
    panels.append(p)


def bargauge(title, ts, x, w, h=8, unit="percent", steps=None, mn=0, mx=100, desc=None):
    p = {"type": "bargauge", "title": title, "id": nid(), "datasource": DS,
         "gridPos": {"h": h, "w": w, "x": x, "y": y[0]}, "targets": ts,
         "fieldConfig": {"defaults": {"unit": unit, "min": mn, "max": mx,
                                      "thresholds": thresholds(steps or GYR),
                                      "color": {"mode": "thresholds"}}, "overrides": []},
         "options": {"reduceOptions": {"calcs": ["lastNotNull"], "fields": "", "values": False},
                     "orientation": "horizontal", "displayMode": "gradient",
                     "showUnfilled": True, "valueMode": "color", "namePlacement": "left",
                     "sizing": "auto"}}
    if desc:
        p["description"] = desc
    panels.append(p)


def table(title, ts, x, w, h, transformations, overrides=None, desc=None, sort=None):
    p = {"type": "table", "title": title, "id": nid(), "datasource": DS,
         "gridPos": {"h": h, "w": w, "x": x, "y": y[0]}, "targets": ts,
         "transformations": transformations,
         "fieldConfig": {"defaults": {"custom": {"align": "auto", "cellOptions": {"type": "auto"}},
                                      "thresholds": thresholds([(None, "green")])},
                         "overrides": overrides or []},
         "options": {"showHeader": True, "cellHeight": "sm",
                     "sortBy": sort or []}}
    if desc:
        p["description"] = desc
    panels.append(p)


def ov(name, props):
    return {"matcher": {"id": "byName", "options": name},
            "properties": [{"id": k, "value": v} for k, v in props.items()]}


def ov_regex(rx, props):
    return {"matcher": {"id": "byRegexp", "options": rx},
            "properties": [{"id": k, "value": v} for k, v in props.items()]}


def nl():
    pass


N = '{job="node"}'
CPU_PCT = ('100 * sum(rate(node_cpu_seconds_total{job="node",mode!~"idle|iowait|steal"}[$__rate_interval])) '
           '/ sum(rate(node_cpu_seconds_total{job="node"}[$__rate_interval]))')
MEM_PCT = '100 * (1 - node_memory_MemAvailable_bytes{job="node"} / node_memory_MemTotal_bytes{job="node"})'
ARRAY_FS = 'job="node",mountpoint=~"/mnt/(disk[0-9]+|cache.*|[a-z0-9_-]+pool.*)"'
REAL_FS = 'job="node",mountpoint=~"/mnt/[^/]+",mountpoint!~"/mnt/(user0?|remotes|addons|rootshare|disks)"'
IFACE = 'job="node",device=~"$iface"'
GPU_BUSY = 'max({__name__=~"igpu_engines_.+_busy"})'
ARC_HW = '* on(chip) group_left(chip_name) node_hwmon_chip_names{job="node",chip_name=~"i915|xe"}'
UPDOWN = [{"type": "value", "options": {"0": {"text": "DOWN", "color": "red", "index": 0},
                                        "1": {"text": "UP", "color": "green", "index": 1}}}]

# ======================================================================= OVERVIEW
row("Overview")
stat("Uptime", targets(tgt(f'time() - node_boot_time_seconds{N}', instant=True)), 0, 3,
     unit="s", graph=False, decimals=0)
panels[-1]["gridPos"]["h"] = 2
y[0] += 2
stat("CPU temp", targets(tgt('max(node_hwmon_temp_celsius{job="node"} * on(chip) group_left(chip_name) node_hwmon_chip_names{job="node",chip_name="k10temp"})')),
     0, 3, h=2, unit="celsius", steps=TEMP, graph=False, decimals=0, desc="Ryzen Tctl (k10temp).")
y[0] -= 2
stat("CPU", targets(tgt(CPU_PCT)), 3, 3, unit="percent", steps=GYR, decimals=1)
stat("RAM", targets(tgt(MEM_PCT)), 6, 3, unit="percent", steps=GYR, decimals=1)
stat("Array used",
     targets(tgt('100 * (1 - node_filesystem_avail_bytes{job="node",mountpoint="/mnt/user"} '
                 '/ node_filesystem_size_bytes{job="node",mountpoint="/mnt/user"})')),
     9, 3, unit="percent", steps=[(None, "green"), (80, "yellow"), (92, "red")], decimals=1, graph=False,
     desc="Usage of /mnt/user (all shares).")
stat("GPU", targets(tgt(GPU_BUSY)), 12, 2, unit="percent", steps=GYR, decimals=0,
     desc="Busiest engine of the Arc GPU.")
stat("Net ↓ / ↑", targets(
    tgt(f'max(rate(node_network_receive_bytes_total{{{IFACE}}}[$__rate_interval]))', "↓"),
    tgt(f'max(rate(node_network_transmit_bytes_total{{{IFACE}}}[$__rate_interval]))', "↑")),
     14, 4, unit="Bps", decimals=1, color_mode="none")
stat("Pi-hole", targets(tgt('pihole_status', instant=True)), 18, 2, graph=False, color_mode="background",
     mappings=[{"type": "value", "options": {"0": {"text": "OFF", "color": "red", "index": 0},
                                             "1": {"text": "ON", "color": "green", "index": 1}}},
               {"type": "special", "options": {"match": "null", "result": {"text": "N/A", "color": "red", "index": 2}}}])
stat("MC servers up", targets(tgt('sum(minecraft_status_healthy)', instant=True)), 20, 2, graph=False,
     steps=[(None, "red"), (1, "green")])
stat("MC players", targets(tgt('sum(minecraft_status_players_online_count)')), 22, 2, decimals=0)
y[0] += 4

# ======================================================================= CPU
row("CPU")
gauge("CPU usage", targets(tgt(CPU_PCT)), 0, 4)
ts_panel("CPU usage by mode",
         targets(tgt('100 * sum by (mode) (rate(node_cpu_seconds_total{job="node",mode!="idle"}[$__rate_interval])) '
                     '/ scalar(sum(rate(node_cpu_seconds_total{job="node"}[$__rate_interval])))', "{{mode}}")),
         4, 10, unit="percent", stack=True, fill=40, mn=0, mx=100)
ts_panel("Load average",
         targets(tgt(f'node_load1{N}', "1m"), tgt(f'node_load5{N}', "5m"), tgt(f'node_load15{N}', "15m")),
         14, 10, mn=0)
y[0] += 6
ts_panel("Per-core usage",
         targets(tgt('100 * sum by (cpu) (rate(node_cpu_seconds_total{job="node",mode!~"idle|iowait|steal"}[$__rate_interval])) '
                     '/ sum by (cpu) (rate(node_cpu_seconds_total{job="node"}[$__rate_interval]))',
                     "core {{cpu}}")),
         0, 14, h=8, unit="percent", fill=0, mn=0, mx=100)
ts_panel("CPU / motherboard temperatures",
         targets(tgt('node_hwmon_temp_celsius{job="node",chip!~".*nvme.*"} '
                     '* on(chip, sensor) group_left(label) node_hwmon_sensor_label{job="node"}',
                     "{{chip}} {{label}}"),
                 tgt('node_hwmon_temp_celsius{job="node",chip!~".*nvme.*"} '
                     'unless on(chip, sensor) node_hwmon_sensor_label{job="node"}', "{{chip}} {{sensor}}")),
         14, 10, h=8, unit="celsius", fill=0,
         desc="Ryzen: k10temp Tctl = CPU package, Tccd1 = the 8-core die. Board sensors appear if the Dynamix System Temperature plugin has loaded their driver.")
y[0] += 8

# ======================================================================= MEMORY
row("Memory")
gauge("RAM usage", targets(tgt(MEM_PCT)), 0, 4)
stat("Total RAM", targets(tgt(f'node_memory_MemTotal_bytes{N}', instant=True)), 4, 3, h=3, unit="bytes", graph=False)
y[0] += 3
stat("Available", targets(tgt(f'node_memory_MemAvailable_bytes{N}')), 4, 3, h=3, unit="bytes", graph=False)
y[0] -= 3
ts_panel("Memory breakdown",
         targets(tgt(f'node_memory_MemTotal_bytes{N} - node_memory_MemAvailable_bytes{N}', "used (apps)"),
                 tgt(f'node_memory_Cached_bytes{N} + node_memory_Buffers_bytes{N}', "cache + buffers"),
                 tgt(f'node_memory_MemFree_bytes{N}', "free"),
                 tgt(f'node_memory_Shmem_bytes{N}', "shared / tmpfs (RAM disk, logs)")),
         7, 9, unit="bytes", mn=0)
ts_panel("Top containers by memory",
         targets(tgt('topk(10, sum by (name) (container_memory_working_set_bytes{job="cadvisor",name!=""}))', "{{name}}")),
         16, 8, unit="bytes", fill=0, mn=0, legend_calcs=("lastNotNull",))
y[0] += 8

# ======================================================================= GPU
row("GPU (Intel Arc A310)")
eng = lambda e: f'igpu_engines_{e}_0_busy'
gauge("Video engine (Quick Sync)", targets(tgt(eng("video"))), 0, 4,
      )
panels[-1]["description"] = "Hardware encode/decode – Plex / Jellyfin / Tdarr transcodes show up here."
gauge("Render / 3D", targets(tgt(eng("render_3d"))), 4, 4)
gauge("GPU temperature", targets(tgt(f'max(node_hwmon_temp_celsius{{job="node"}} {ARC_HW})')), 8, 4,
      unit="celsius", steps=TEMP, mx=100)
panels[-1]["description"] = "From the kernel's hwmon sensors. Shows 'No data' if your Unraid kernel/driver doesn't expose Arc temperature."
stat("GPU power", targets(tgt('igpu_power_gpu', "intel_gpu_top"),
                          tgt(f'sum(rate(node_hwmon_energy_joule_total{{job="node"}}[$__rate_interval]) {ARC_HW})', "board (hwmon)")),
     12, 4, h=3, unit="watt", decimals=1, color_mode="none")
stat("Fan", targets(tgt(f'max(node_hwmon_fan_rpm{{job="node"}} {ARC_HW})')), 16, 4, h=3, unit="rpm", decimals=0,
     desc="From hwmon; the A310 often stops its fan at idle (0 rpm is normal).")
stat("Video enhance", targets(tgt(eng("video_enhance"))), 20, 4, h=3, unit="percent", decimals=0,
     steps=GYR, desc="Scaling / tone-mapping / deinterlacing during transcodes.")
y[0] += 3
stat("Clock", targets(tgt('igpu_frequency_actual')), 12, 4, h=3, unit="rotmhz", decimals=0)
stat("Idle (RC6)", targets(tgt('igpu_rc6')), 16, 4, h=3, unit="percent", decimals=0,
     desc="Share of time the GPU is power-gated. High = idle.")
stat("Blitter", targets(tgt(eng("blitter"))), 20, 4, h=3, unit="percent", decimals=0, steps=GYR)
y[0] += 3
ts_panel("Engine load",
         targets(tgt(eng("video"), "Video (Quick Sync)"), tgt(eng("video_enhance"), "Video enhance"),
                 tgt(eng("render_3d"), "Render / 3D"), tgt(eng("blitter"), "Blitter")),
         0, 12, unit="percent", mn=0, mx=100, fill=5)
ts_panel("Clock, power & temperature",
         targets(tgt('igpu_frequency_actual', "clock"), tgt('igpu_frequency_requested', "clock requested"),
                 tgt('igpu_power_gpu', "power"),
                 tgt(f'max(node_hwmon_temp_celsius{{job="node"}} {ARC_HW})', "temp")),
         12, 12, unit="rotmhz", fill=0,
         overrides=[ov("power", {"unit": "watt", "custom.axisPlacement": "right"}),
                    ov("temp", {"unit": "celsius", "custom.axisPlacement": "right"}),
                    ov("clock requested", {"custom.lineStyle": {"fill": "dash", "dash": [6, 6]}})])
y[0] += 8

# ======================================================================= STORAGE
row("Storage")
bargauge("Array disks & pools – used",
         targets(tgt(f'100 * (1 - node_filesystem_avail_bytes{{{REAL_FS}}} / node_filesystem_size_bytes{{{REAL_FS}}})',
                     "{{mountpoint}}", instant=True)),
         0, 8, h=10, steps=[(None, "green"), (80, "yellow"), (92, "red")],
         desc="Every /mnt/diskN and pool (cache, etc.) mounted on the Unraid host.")
table("Filesystems",
      targets(tgt(f'node_filesystem_size_bytes{{{REAL_FS}}}', instant=True, fmt="table"),
              tgt(f'node_filesystem_size_bytes{{{REAL_FS}}} - node_filesystem_avail_bytes{{{REAL_FS}}}',
                  instant=True, fmt="table"),
              tgt(f'node_filesystem_avail_bytes{{{REAL_FS}}}', instant=True, fmt="table"),
              tgt(f'100 * (1 - node_filesystem_avail_bytes{{{REAL_FS}}} / node_filesystem_size_bytes{{{REAL_FS}}})',
                  instant=True, fmt="table")),
      8, 9, 10,
      [{"id": "merge", "options": {}},
       {"id": "organize", "options": {
           "excludeByName": {"Time": True, "__name__": True, "job": True, "instance": True, "device_error": True},
           "indexByName": {"mountpoint": 0, "device": 1, "fstype": 2, "Value #A": 3, "Value #B": 4,
                           "Value #C": 5, "Value #D": 6},
           "renameByName": {"mountpoint": "Mount", "device": "Device", "fstype": "FS", "Value #A": "Size",
                            "Value #B": "Used", "Value #C": "Free", "Value #D": "Used %"}}}],
      overrides=[ov_regex("Size|Used|Free", {"unit": "bytes"}),
                 ov("Used %", {"unit": "percent", "min": 0, "max": 100,
                               "custom.cellOptions": {"type": "gauge", "mode": "gradient"},
                               "thresholds": thresholds([(None, "green"), (80, "yellow"), (92, "red")])})],
      sort=[{"displayName": "Mount", "desc": False}])
table("Disk health (SMART)",
      targets(tgt('smartctl_device_temperature{temperature_type="current"}', instant=True, fmt="table"),
              tgt('smartctl_device_smart_status', instant=True, fmt="table"),
              tgt('smartctl_device_power_on_seconds / 3600', instant=True, fmt="table"),
              tgt('smartctl_device_capacity_bytes', instant=True, fmt="table")),
      17, 7, 10,
      [{"id": "joinByField", "options": {"byField": "device", "mode": "outer"}},
       {"id": "filterFieldsByName", "options": {"include": {"pattern": "^(device|Value #.*)$"}}},
       {"id": "organize", "options": {
           "renameByName": {"device": "Disk", "Value #A": "Temp", "Value #B": "SMART",
                            "Value #C": "Power-on h", "Value #D": "Size"}}}],
      overrides=[ov("Temp", {"unit": "celsius", "custom.cellOptions": {"type": "color-background"},
                             "thresholds": thresholds(DISKTEMP)}),
                 ov("SMART", {"mappings": [{"type": "value", "options": {
                     "0": {"text": "FAIL", "color": "red", "index": 0},
                     "1": {"text": "OK", "color": "green", "index": 1}}}],
                     "custom.cellOptions": {"type": "color-text"}}),
                 ov("Power-on h", {"unit": "none", "decimals": 0}),
                 ov("Size", {"unit": "bytes"})],
      desc="Spun-down disks are skipped (no wake-ups), so their temperature shows the last value or is empty.")
y[0] += 10
ts_panel("Disk read / write",
         targets(tgt('sum by (device) (rate(node_disk_read_bytes_total{job="node",device=~"(sd[a-z]+|nvme[0-9]+n[0-9]+|md[0-9]+.*)"}[$__rate_interval]))',
                     "{{device}} read"),
                 tgt('-sum by (device) (rate(node_disk_written_bytes_total{job="node",device=~"(sd[a-z]+|nvme[0-9]+n[0-9]+|md[0-9]+.*)"}[$__rate_interval]))',
                     "{{device}} write")),
         0, 12, unit="Bps", fill=10, desc="Reads above zero, writes below zero.")
ts_panel("Disk temperatures",
         targets(tgt('smartctl_device_temperature{temperature_type="current"}', "{{device}}"),
                 tgt('node_hwmon_temp_celsius{job="node",chip=~".*nvme.*",sensor="temp1"}', "{{chip}}")),
         12, 6, unit="celsius", fill=0, legend_calcs=("lastNotNull", "max"))
ts_panel("Disk busy %",
         targets(tgt('100 * rate(node_disk_io_time_seconds_total{job="node",device=~"(sd[a-z]+|nvme[0-9]+n[0-9]+)"}[$__rate_interval])',
                     "{{device}}")),
         18, 6, unit="percent", fill=0, mn=0, mx=100, legend_calcs=("mean", "max"))
y[0] += 8

# ======================================================================= NETWORK
row("Network")
stat("Download now", targets(tgt(f'max(rate(node_network_receive_bytes_total{{{IFACE}}}[$__rate_interval]))')),
     0, 4, unit="Bps", decimals=1)
stat("Upload now", targets(tgt(f'max(rate(node_network_transmit_bytes_total{{{IFACE}}}[$__rate_interval]))')),
     4, 4, unit="Bps", decimals=1)
stat("Downloaded (range)", targets(tgt(f'max(increase(node_network_receive_bytes_total{{{IFACE}}}[$__range]))', instant=True)),
     8, 4, unit="bytes", graph=False, decimals=1)
stat("Uploaded (range)", targets(tgt(f'max(increase(node_network_transmit_bytes_total{{{IFACE}}}[$__range]))', instant=True)),
     12, 4, unit="bytes", graph=False, decimals=1)
stat("Link speed", targets(tgt(f'node_network_speed_bytes{{{IFACE}}} * 8 > 0', "{{device}}", instant=True)),
     16, 4, unit="bps", graph=False)
stat("Errors + drops (range)",
     targets(tgt(f'sum(increase(node_network_receive_errs_total{{{IFACE}}}[$__range]) + increase(node_network_transmit_errs_total{{{IFACE}}}[$__range]) '
                 f'+ increase(node_network_receive_drop_total{{{IFACE}}}[$__range]) + increase(node_network_transmit_drop_total{{{IFACE}}}[$__range]))',
                 instant=True)),
     20, 4, graph=False, decimals=0, steps=[(None, "green"), (1, "yellow"), (1000, "red")])
y[0] += 4
ts_panel("Traffic per interface",
         targets(tgt(f'rate(node_network_receive_bytes_total{{{IFACE}}}[$__rate_interval]) * 8', "{{device}} ↓ in"),
                 tgt(f'-rate(node_network_transmit_bytes_total{{{IFACE}}}[$__rate_interval]) * 8', "{{device}} ↑ out")),
         0, 16, h=9, unit="bps", fill=15, desc="Download above zero, upload below zero.")
ts_panel("Packets per second",
         targets(tgt(f'sum(rate(node_network_receive_packets_total{{{IFACE}}}[$__rate_interval]))', "rx"),
                 tgt(f'-sum(rate(node_network_transmit_packets_total{{{IFACE}}}[$__rate_interval]))', "tx")),
         16, 8, h=9, unit="pps", fill=10, legend_calcs=("mean", "max"))
y[0] += 9
ts_panel("Top containers by network traffic",
         targets(tgt('topk(8, sum by (name) (rate(container_network_receive_bytes_total{job="cadvisor",name!=""}[$__rate_interval]) '
                     '+ rate(container_network_transmit_bytes_total{job="cadvisor",name!=""}[$__rate_interval])))', "{{name}}")),
         0, 12, unit="Bps", fill=0, mn=0,
         desc="Containers on bridge / custom networks. Host-network containers are counted on the host interface instead.")
ts_panel("Errors & drops",
         targets(tgt(f'rate(node_network_receive_errs_total{{{IFACE}}}[$__rate_interval])', "{{device}} rx errors"),
                 tgt(f'rate(node_network_transmit_errs_total{{{IFACE}}}[$__rate_interval])', "{{device}} tx errors"),
                 tgt(f'rate(node_network_receive_drop_total{{{IFACE}}}[$__rate_interval])', "{{device}} rx drops"),
                 tgt(f'rate(node_network_transmit_drop_total{{{IFACE}}}[$__rate_interval])', "{{device}} tx drops")),
         12, 6, unit="pps", fill=0, legend_calcs=("max",))
ts_panel("TCP connections",
         targets(tgt(f'node_netstat_Tcp_CurrEstab{N}', "established"),
                 tgt(f'node_sockstat_TCP_tw{N}', "time-wait")),
         18, 6, fill=0, legend_calcs=("lastNotNull", "max"))
y[0] += 8

# ======================================================================= DOCKER
row("Docker containers")
ts_panel("Top containers by CPU",
         targets(tgt('topk(10, sum by (name) (rate(container_cpu_usage_seconds_total{job="cadvisor",name!=""}[$__rate_interval])) * 100)',
                     "{{name}}")),
         0, 12, unit="percent", fill=0, mn=0, desc="100% = one full core.")
stat("Running containers", targets(tgt('count(container_last_seen{job="cadvisor",name!=""})')), 12, 4, h=8,
     decimals=0)
bargauge("Container memory", targets(tgt('topk(10, sum by (name) (container_memory_working_set_bytes{job="cadvisor",name!=""}))',
                                         "{{name}}", instant=True)),
         16, 8, unit="bytes", mx=None, steps=[(None, "blue")])
panels[-1]["fieldConfig"]["defaults"].pop("max")
y[0] += 8

# ======================================================================= PI-HOLE
row("Pi-hole")
stat("Queries today", targets(tgt('pihole_dns_queries_today')), 0, 4, decimals=0)
stat("Blocked today", targets(tgt('pihole_ads_blocked_today')), 4, 4, decimals=0, steps=[(None, "red")])
stat("% blocked", targets(tgt('pihole_ads_percentage_today')), 8, 4, unit="percent", decimals=1,
     steps=[(None, "orange")])
stat("Domains on blocklist", targets(tgt('pihole_domains_being_blocked')), 12, 4, graph=False, decimals=0,
     steps=[(None, "purple")])
stat("Active clients", targets(tgt('pihole_unique_clients')), 16, 4, decimals=0, steps=[(None, "blue")])
stat("Cached / forwarded", targets(tgt('pihole_queries_cached', "cached"), tgt('pihole_queries_forwarded', "forwarded")),
     20, 4, decimals=0, color_mode="none")
y[0] += 4
ts_panel("Queries vs blocked (per 5 min)",
         targets(tgt('clamp_min(delta(pihole_dns_queries_today[5m]), 0)', "queries"),
                 tgt('clamp_min(delta(pihole_ads_blocked_today[5m]), 0)', "blocked")),
         0, 12, h=9, fill=20,
         overrides=[ov("blocked", {"color": {"mode": "fixed", "fixedColor": "red"}}),
                    ov("queries", {"color": {"mode": "fixed", "fixedColor": "green"}})])
bargauge("Top blocked domains", targets(tgt('topk(10, pihole_top_ads)', "{{domain}}", instant=True)),
         12, 6, h=9, unit="none", mx=None, steps=[(None, "red")])
panels[-1]["fieldConfig"]["defaults"].pop("max")
bargauge("Top clients", targets(tgt('topk(10, pihole_top_sources)', "{{source}}", instant=True)),
         18, 6, h=9, unit="none", mx=None, steps=[(None, "blue")])
panels[-1]["fieldConfig"]["defaults"].pop("max")
y[0] += 9
bargauge("Top permitted domains", targets(tgt('topk(10, pihole_top_queries)', "{{domain}}", instant=True)),
         0, 8, h=8, unit="none", mx=None, steps=[(None, "green")])
panels[-1]["fieldConfig"]["defaults"].pop("max")
panels.append({"type": "piechart", "title": "Query types", "id": nid(), "datasource": DS,
               "gridPos": {"h": 8, "w": 8, "x": 8, "y": y[0]},
               "targets": targets(tgt('pihole_querytypes > 0', "{{type}}", instant=True)),
               "fieldConfig": {"defaults": {"unit": "percent", "color": {"mode": "palette-classic"}}, "overrides": []},
               "options": {"reduceOptions": {"calcs": ["lastNotNull"], "fields": "", "values": False},
                           "pieType": "donut", "legend": {"displayMode": "table", "placement": "right", "values": ["value"]}}})
panels.append({"type": "piechart", "title": "Upstream DNS servers", "id": nid(), "datasource": DS,
               "gridPos": {"h": 8, "w": 8, "x": 16, "y": y[0]},
               "targets": targets(tgt('pihole_forward_destinations > 0', "{{destination}}", instant=True)),
               "fieldConfig": {"defaults": {"unit": "percent", "color": {"mode": "palette-classic"}}, "overrides": []},
               "options": {"reduceOptions": {"calcs": ["lastNotNull"], "fields": "", "values": False},
                           "pieType": "donut", "legend": {"displayMode": "table", "placement": "right", "values": ["value"]}}})
y[0] += 8

# ======================================================================= MINECRAFT
row("Minecraft servers")
MC = 'server_host=~"$mc_server"'


def mcj(expr):
    """Give extra-exporter series the same labels as mc-monitor's, so table rows merge per server."""
    return sb(f'({expr}) + on(server_host, server_port) group_left(server_version) '
              f'(0 * minecraft_status_healthy{{{MC}}})')


def sb(expr):
    """Same label set for every table query (different jobs otherwise split one server into several rows)."""
    return f'sum by (server_host, server_port, server_version) ({expr})'


MC_CPU = 'rate(minecraft_process_cpu_seconds_total[$__rate_interval]) * 100'
table("Servers",
      targets(tgt(sb(f'minecraft_status_healthy{{{MC}}}'), instant=True, fmt="table"),
              tgt(sb(f'minecraft_status_players_online_count{{{MC}}}'), instant=True, fmt="table"),
              tgt(sb(f'minecraft_status_players_max_count{{{MC}}}'), instant=True, fmt="table"),
              tgt(mcj('minecraft_tps'), instant=True, fmt="table"),
              tgt(mcj('minecraft_tick_time_seconds{stat="mean"}') .replace('{stat="mean"})', '{stat="mean"} * 1000)'),
                  instant=True, fmt="table"),
              tgt(mcj('minecraft_process_resident_memory_bytes'), instant=True, fmt="table"),
              tgt(mcj(MC_CPU), instant=True, fmt="table"),
              tgt(mcj('time() - minecraft_process_start_time_seconds'), instant=True, fmt="table"),
              tgt(sb(f'minecraft_status_response_time_seconds{{{MC}}}'), instant=True, fmt="table")),
      0, 24, 6,
      [{"id": "merge", "options": {}},
       {"id": "organize", "options": {
           "excludeByName": {"Time": True, "__name__": True, "job": True, "instance": True, "stat": True,
                             "server_edition": True},
           "indexByName": {"server_host": 0, "server_port": 1, "server_version": 2, "Value #A": 3, "Value #B": 4,
                           "Value #C": 5, "Value #D": 6, "Value #E": 7, "Value #F": 8, "Value #G": 9,
                           "Value #H": 10, "Value #I": 11},
           "renameByName": {"server_host": "Host", "server_port": "Port", "server_version": "Version",
                            "Value #A": "Status", "Value #B": "Players", "Value #C": "Max",
                            "Value #D": "TPS", "Value #E": "MSPT", "Value #F": "Memory", "Value #G": "CPU",
                            "Value #H": "Uptime", "Value #I": "Ping"}}}],
      overrides=[ov("Status", {"mappings": UPDOWN, "custom.cellOptions": {"type": "color-background"}}),
                 ov("TPS", {"decimals": 1, "custom.cellOptions": {"type": "color-text"},
                            "thresholds": thresholds([(None, "red"), (15, "yellow"), (19, "green")])}),
                 ov("MSPT", {"unit": "ms", "decimals": 1, "custom.cellOptions": {"type": "color-text"},
                             "thresholds": thresholds([(None, "green"), (40, "yellow"), (50, "red")])}),
                 ov("Memory", {"unit": "bytes"}),
                 ov("CPU", {"unit": "percent", "decimals": 0}),
                 ov("Uptime", {"unit": "s", "decimals": 0}),
                 ov("Ping", {"unit": "s", "decimals": 3})],
      desc="TPS/MSPT need RCON (MC_RCON). Memory/CPU come from each server's Java process. CPU 100% = one core.")
y[0] += 6
ts_panel("TPS",
         targets(tgt(f'minecraft_tps{{{MC}}}', "{{server_host}}:{{server_port}}")),
         0, 8, h=7, mn=0, mx=20, fill=10, legend_calcs=("mean", "min", "lastNotNull"),
         desc="Ticks per second (20 = perfect). Read over RCON with the vanilla `tick query` command.")
panels[-1]["fieldConfig"]["defaults"]["decimals"] = 1
ts_panel("Tick time (MSPT)",
         targets(tgt(f'minecraft_tick_time_seconds{{{MC},stat="mean"}} * 1000', "{{server_host}}:{{server_port}} mean"),
                 tgt(f'minecraft_tick_time_seconds{{{MC},stat="p95"}} * 1000', "{{server_host}}:{{server_port}} p95")),
         8, 8, h=7, unit="ms", mn=0, fill=0, legend_calcs=("mean", "max"),
         desc="Milliseconds per tick. Above 50 ms the server can't keep 20 TPS.")
ts_panel("Players online",
         targets(tgt(f'minecraft_status_players_online_count{{{MC}}}', "{{server_host}}:{{server_port}}")),
         16, 8, h=7, fill=15, mn=0, legend_calcs=("lastNotNull", "max"))
panels[-1]["fieldConfig"]["defaults"]["decimals"] = 0
panels[-1]["fieldConfig"]["defaults"]["custom"]["lineInterpolation"] = "stepAfter"
y[0] += 7
ts_panel("Server memory (RSS)",
         targets(tgt(f'minecraft_process_resident_memory_bytes{{{MC}}}', "{{server_host}}:{{server_port}}"),
                 tgt(f'minecraft_process_max_heap_bytes{{{MC}}}', "{{server_host}}:{{server_port}} -Xmx")),
         0, 8, h=7, unit="bytes", mn=0, fill=10, legend_calcs=("lastNotNull", "max"),
         overrides=[ov_regex(".*-Xmx", {"custom.lineStyle": {"fill": "dash", "dash": [6, 6]}, "custom.fillOpacity": 0})],
         desc="Memory used by each server's Java process. Dashed line = configured max heap.")
ts_panel("Server CPU",
         targets(tgt(f'rate(minecraft_process_cpu_seconds_total{{{MC}}}[$__rate_interval]) * 100', "{{server_host}}:{{server_port}}")),
         8, 8, h=7, unit="percent", mn=0, fill=5, legend_calcs=("mean", "max"), desc="100% = one full core.")
panels.append({"type": "state-timeline", "title": "Uptime history", "id": nid(), "datasource": DS,
               "gridPos": {"h": 7, "w": 8, "x": 16, "y": y[0]},
               "targets": targets(tgt(f'minecraft_status_healthy{{{MC}}}', "{{server_host}}:{{server_port}}")),
               "fieldConfig": {"defaults": {"mappings": UPDOWN, "color": {"mode": "thresholds"},
                                            "thresholds": thresholds([(None, "red"), (1, "green")])},
                               "overrides": []},
               "options": {"showValue": "never", "mergeValues": True, "rowHeight": 0.8,
                           "legend": {"showLegend": False}}})
y[0] += 7


def save(dashboard, name):
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "rootfs", "etc", "grafana", "dashboards", name)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(dashboard, f, indent=2, ensure_ascii=False)
    print(f"{name}: {len(dashboard['panels'])} panels")


ANNOT = {"list": [{"builtIn": 1, "datasource": {"type": "grafana", "uid": "-- Grafana --"},
                   "enable": True, "hide": True, "iconColor": "rgba(0, 211, 255, 1)",
                   "name": "Annotations & Alerts", "type": "dashboard"}]}

save({
    "uid": "sanctorium",
    "title": "Sanctorium – Details",
    "tags": ["unraid", "homelab", "pihole", "minecraft", "intel-arc"],
    "timezone": "browser",
    "editable": True,
    "graphTooltip": 1,
    "refresh": "30s",
    "schemaVersion": 39,
    "time": {"from": "now-6h", "to": "now"},
    "timepicker": {"refresh_intervals": ["10s", "30s", "1m", "5m", "15m"]},
    "links": [{"title": "Overview", "type": "link", "icon": "dashboard", "url": "/d/sanctorium-overview"}],
    "templating": {"list": [
        {"name": "iface", "label": "Network interface", "type": "query", "datasource": DS,
         "query": {"query": 'label_values(node_network_receive_bytes_total{job="node"}, device)', "refId": "iface"},
         "definition": 'label_values(node_network_receive_bytes_total{job="node"}, device)',
         "regex": "/^(eth.*|bond.*|br[0-9]+|en.*|wg.*)$/", "refresh": 2, "includeAll": True, "multi": True,
         "allValue": "(eth.*|bond.*|br[0-9]+|en.*|wg.*)",
         "current": {"selected": True, "text": ["All"], "value": ["$__all"]}, "sort": 1},
        {"name": "mc_server", "label": "MC server", "type": "query", "datasource": DS,
         "query": {"query": "label_values(minecraft_status_healthy, server_host)", "refId": "mc"},
         "definition": "label_values(minecraft_status_healthy, server_host)",
         "refresh": 2, "includeAll": True, "multi": True, "allValue": ".*",
         "current": {"selected": True, "text": ["All"], "value": ["$__all"]}, "sort": 1},
    ]},
    "annotations": ANNOT,
    "panels": list(panels),
}, "sanctorium.json")

# ======================================================================= AT-A-GLANCE OVERVIEW
panels.clear()
y[0] = 0
# Unraid shows the same traffic on eth0, bond0 and br0 – take the busiest instead of adding them up.
NET_RX = 'max(rate(node_network_receive_bytes_total{job="node",device=~"br[0-9]+|bond[0-9]+|eth[0-9]+"}[$__rate_interval]))'
NET_TX = 'max(rate(node_network_transmit_bytes_total{job="node",device=~"br[0-9]+|bond[0-9]+|eth[0-9]+"}[$__rate_interval]))'
CPU_TEMP = ('max(node_hwmon_temp_celsius{job="node"} * on(chip) group_left(chip_name) '
            'node_hwmon_chip_names{job="node",chip_name="k10temp"})')

stat("CPU", targets(tgt(CPU_PCT)), 0, 3, unit="percent", steps=GYR, decimals=0)
stat("CPU temp", targets(tgt(CPU_TEMP)), 3, 3, unit="celsius", steps=TEMP, decimals=0)
stat("RAM", targets(tgt(MEM_PCT)), 6, 3, unit="percent", steps=GYR, decimals=0)
stat("GPU", targets(tgt(GPU_BUSY)), 9, 3, unit="percent", steps=GYR, decimals=0, desc="Busiest Arc engine.")
stat("GPU power", targets(tgt('igpu_power_gpu')), 12, 3, unit="watt", decimals=0, color_mode="none")
stat("Array used",
     targets(tgt('100 * (1 - node_filesystem_avail_bytes{job="node",mountpoint="/mnt/user"} '
                 '/ node_filesystem_size_bytes{job="node",mountpoint="/mnt/user"})')),
     15, 3, unit="percent", steps=[(None, "green"), (80, "yellow"), (92, "red")], decimals=1, graph=False)
stat("Download", targets(tgt(NET_RX)), 18, 3, unit="Bps", decimals=1, color_mode="none")
stat("Upload", targets(tgt(NET_TX)), 21, 3, unit="Bps", decimals=1, color_mode="none")
y[0] += 4

bargauge("Disks & pools", targets(tgt(f'100 * (1 - node_filesystem_avail_bytes{{{REAL_FS}}} / node_filesystem_size_bytes{{{REAL_FS}}})',
                                      "{{mountpoint}}", instant=True)),
         0, 7, h=8, steps=[(None, "green"), (80, "yellow"), (92, "red")])
bargauge("Disk temps", targets(tgt('smartctl_device_temperature{temperature_type="current"}', "{{device}}", instant=True)),
         7, 5, h=8, unit="celsius", steps=DISKTEMP, mn=20, mx=60)
bargauge("Top containers – CPU",
         targets(tgt('topk(6, sum by (name) (rate(container_cpu_usage_seconds_total{job="cadvisor",name!=""}[$__rate_interval])) * 100)',
                     "{{name}}", instant=True)),
         12, 6, h=8, mx=None, steps=[(None, "blue")], desc="100% = one core.")
panels[-1]["fieldConfig"]["defaults"].pop("max")
bargauge("Top containers – memory",
         targets(tgt('topk(6, sum by (name) (container_memory_working_set_bytes{job="cadvisor",name!=""}))',
                     "{{name}}", instant=True)),
         18, 6, h=8, unit="bytes", mx=None, steps=[(None, "purple")])
panels[-1]["fieldConfig"]["defaults"].pop("max")
y[0] += 8

MC = 'server_host=~".*"'
table("Minecraft",
      targets(tgt(sb('minecraft_status_healthy'), instant=True, fmt="table"),
              tgt(sb('minecraft_status_players_online_count'), instant=True, fmt="table"),
              tgt(mcj('minecraft_tps'), instant=True, fmt="table"),
              tgt(mcj('minecraft_process_resident_memory_bytes'), instant=True, fmt="table"),
              tgt(mcj(MC_CPU), instant=True, fmt="table")),
      0, 14, 7,
      [{"id": "merge", "options": {}},
       {"id": "organize", "options": {
           "excludeByName": {"Time": True, "__name__": True, "job": True, "instance": True, "server_host": True,
                             "server_edition": True},
           "indexByName": {"server_port": 0, "server_version": 1, "Value #A": 2, "Value #B": 3, "Value #C": 4,
                           "Value #D": 5, "Value #E": 6},
           "renameByName": {"server_port": "Server (port)", "server_version": "Version", "Value #A": "Status",
                            "Value #B": "Players", "Value #C": "TPS", "Value #D": "Memory", "Value #E": "CPU"}}}],
      overrides=[ov("Status", {"mappings": UPDOWN, "custom.cellOptions": {"type": "color-background"}}),
                 ov("TPS", {"decimals": 1, "custom.cellOptions": {"type": "color-text"},
                            "thresholds": thresholds([(None, "red"), (15, "yellow"), (19, "green")])}),
                 ov("Memory", {"unit": "bytes"}),
                 ov("CPU", {"unit": "percent", "decimals": 0})])
stat("DNS queries today", targets(tgt('pihole_dns_queries_today')), 14, 4, decimals=0, graph=False)
stat("Blocked", targets(tgt('pihole_ads_percentage_today')), 18, 3, unit="percent", decimals=1,
     steps=[(None, "orange")], graph=False)
stat("Pi-hole", targets(tgt('pihole_status', instant=True)), 21, 3, graph=False, color_mode="background",
     mappings=[{"type": "value", "options": {"0": {"text": "OFF", "color": "red", "index": 0},
                                             "1": {"text": "ON", "color": "green", "index": 1}}},
               {"type": "special", "options": {"match": "null", "result": {"text": "N/A", "color": "red", "index": 2}}}])
y[0] += 4
stat("Ads blocked today", targets(tgt('pihole_ads_blocked_today')), 14, 4, h=3, decimals=0, graph=False,
     steps=[(None, "red")])
stat("Clients", targets(tgt('pihole_unique_clients')), 18, 3, h=3, decimals=0, graph=False, steps=[(None, "blue")])
stat("Uptime", targets(tgt('time() - node_boot_time_seconds{job="node"}', instant=True)), 21, 3, h=3,
     unit="s", graph=False, decimals=0, color_mode="none")
y[0] += 3

ts_panel("CPU · RAM · GPU",
         targets(tgt(CPU_PCT, "CPU"), tgt(MEM_PCT, "RAM"), tgt(GPU_BUSY, "GPU")),
         0, 12, h=8, unit="percent", mn=0, mx=100, fill=8, legend_calcs=("mean", "max"))
ts_panel("Network",
         targets(tgt(NET_RX, "download"), tgt(f'-{NET_TX}', "upload")),
         12, 12, h=8, unit="Bps", fill=15, legend_calcs=("mean", "max"))
y[0] += 8

save({
    "uid": "sanctorium-overview",
    "title": "Sanctorium – Overview",
    "tags": ["unraid", "homelab", "overview"],
    "timezone": "browser",
    "editable": True,
    "graphTooltip": 1,
    "refresh": "10s",
    "schemaVersion": 39,
    "time": {"from": "now-3h", "to": "now"},
    "timepicker": {"refresh_intervals": ["5s", "10s", "30s", "1m", "5m"]},
    "links": [{"title": "Details", "type": "link", "icon": "dashboard", "url": "/d/sanctorium"}],
    "templating": {"list": []},
    "annotations": ANNOT,
    "panels": list(panels),
}, "overview.json")
