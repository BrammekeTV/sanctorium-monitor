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


# per-process / per-container CPU as % of the WHOLE CPU (all threads), same scale as the CPU gauge
CORES = 'scalar(count(count by (cpu) (node_cpu_seconds_total{job="node"})))'


def ts_panel(title, ts, x, w, h=8, unit="none", stack=False, fill=18, mn=None, mx=None,
             overrides=None, desc=None, legend_calcs=("mean", "max", "lastNotNull"), legend="table",
             legend_place="bottom", decimals=None, steps=None, threshold_style=None, palette="palette-classic"):
    d = {"unit": unit, "color": {"mode": palette},
         "custom": {"drawStyle": "line", "lineWidth": 2, "lineInterpolation": "smooth", "fillOpacity": fill,
                    "showPoints": "never", "spanNulls": True, "gradientMode": "opacity",
                    "axisBorderShow": False, "axisSoftMin": 0,
                    "stacking": {"mode": "normal" if stack else "none", "group": "A"}}}
    if mn is not None:
        d["min"] = mn
    if mx is not None:
        d["max"] = mx
    if decimals is not None:
        d["decimals"] = decimals
    if steps:
        d["thresholds"] = thresholds(steps)
    if threshold_style:  # "line+area", "dashed", "area" ...
        d["custom"]["thresholdsStyle"] = {"mode": threshold_style}
    leg = {"displayMode": legend, "placement": legend_place, "calcs": list(legend_calcs) if legend == "table" else [],
           "showLegend": legend != "hidden"}
    if legend == "table" and "mean" in legend_calcs:
        leg.update({"sortBy": "Mean", "sortDesc": True})
    p = {"type": "timeseries", "title": title, "id": nid(), "datasource": DS,
         "gridPos": {"h": h, "w": w, "x": x, "y": y[0]}, "targets": ts,
         "fieldConfig": {"defaults": d, "overrides": overrides or []},
         "options": {"tooltip": {"mode": "multi", "sort": "desc"}, "legend": leg}}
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
stat("Containers", targets(tgt('count(container_last_seen{job="cadvisor",name!=""})')), 18, 2, decimals=0,
     graph=False, steps=[(None, "blue")])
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
         targets(tgt(f'topk(10, sum by (name) (rate(container_cpu_usage_seconds_total{{job="cadvisor",name!=""}}[$__rate_interval])) * 100 / {CORES})',
                     "{{name}}")),
         0, 12, unit="percent", fill=0, mn=0, desc="% of the whole CPU (all threads), same scale as the CPU gauge.")
stat("Running containers", targets(tgt('count(container_last_seen{job="cadvisor",name!=""})')), 12, 4, h=8,
     decimals=0)
bargauge("Container memory", targets(tgt('topk(10, sum by (name) (container_memory_working_set_bytes{job="cadvisor",name!=""}))',
                                         "{{name}}", instant=True)),
         16, 8, unit="bytes", mx=None, steps=[(None, "blue")])
panels[-1]["fieldConfig"]["defaults"].pop("max")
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


MC_CPU = f'rate(minecraft_process_cpu_seconds_total[$__rate_interval]) * 100 / {CORES}'
# TPS/MSPT: prefer the server-side metrics mod (tick histogram), fall back to RCON `tick query`.
SBP = 'sum by (server_host, server_port)'
TPS_ANY = (f'{SBP} (clamp_max(rate(mc_server_tick_seconds_count[1m]), 20)) '
           f'or {SBP} (minecraft_tps)')
MSPT_ANY = (f'1000 * {SBP} (rate(mc_server_tick_seconds_sum[1m]) / rate(mc_server_tick_seconds_count[1m])) '
            f'or 1000 * {SBP} (minecraft_tick_time_seconds{{stat="mean"}})')
MSPT_P95 = (f'1000 * histogram_quantile(0.95, sum by (le, server_host, server_port) (rate(mc_server_tick_seconds_bucket[5m]))) '
            f'or 1000 * {SBP} (minecraft_tick_time_seconds{{stat="p95"}})')
HEAP_USED = 'jvm_memory_bytes_used{job="minecraft_mod",area="heap"} or jvm_memory_used_bytes{job="minecraft_mod",area="heap"}'
HEAP_MAX = 'jvm_memory_bytes_max{job="minecraft_mod",area="heap"} or jvm_memory_max_bytes{job="minecraft_mod",area="heap"}'
table("Servers",
      targets(tgt(sb(f'minecraft_status_healthy{{{MC}}}'), instant=True, fmt="table"),
              tgt(sb(f'minecraft_status_players_online_count{{{MC}}}'), instant=True, fmt="table"),
              tgt(sb(f'minecraft_status_players_max_count{{{MC}}}'), instant=True, fmt="table"),
              tgt(mcj(TPS_ANY), instant=True, fmt="table"),
              tgt(mcj(MSPT_ANY), instant=True, fmt="table"),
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
      desc="TPS/MSPT need RCON (MC_RCON). Memory/CPU come from each server's Java process. CPU = % of the whole CPU.")
y[0] += 6
ts_panel("TPS",
         targets(tgt(TPS_ANY, "{{server_host}}:{{server_port}}")),
         0, 8, h=7, mn=0, mx=20, fill=10, legend_calcs=("mean", "min", "lastNotNull"),
         desc="Ticks per second (20 = perfect). Read over RCON with the vanilla `tick query` command.")
panels[-1]["fieldConfig"]["defaults"]["decimals"] = 1
ts_panel("Tick time (MSPT)",
         targets(tgt(MSPT_ANY, "{{server_host}}:{{server_port}} mean"),
                 tgt(MSPT_P95, "{{server_host}}:{{server_port}} p95")),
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
         8, 8, h=7, unit="percent", mn=0, fill=5, legend_calcs=("mean", "max"), desc="% of the whole CPU (all threads).")
panels.append({"type": "state-timeline", "title": "Uptime history", "id": nid(), "datasource": DS,
               "gridPos": {"h": 7, "w": 8, "x": 16, "y": y[0]},
               "targets": targets(tgt(f'minecraft_status_healthy{{{MC}}}', "{{server_host}}:{{server_port}}")),
               "fieldConfig": {"defaults": {"mappings": UPDOWN, "color": {"mode": "thresholds"},
                                            "thresholds": thresholds([(None, "red"), (1, "green")])},
                               "overrides": []},
               "options": {"showValue": "never", "mergeValues": True, "rowHeight": 0.8,
                           "legend": {"showLegend": False}}})
y[0] += 7

ts_panel("Entities by type (top 10)",
         targets(tgt('topk(10, sum by (server_port, type) (mc_entities_total))', ":{{server_port}} {{type}}")),
         0, 8, h=8, fill=10, mn=0, legend_calcs=("lastNotNull", "max"), legend_place="right", decimals=0,
         desc="Needs the server-side 'Prometheus Exporter' mod. Lots of items/mobs = lag.")
panels[-1]["options"]["legend"]["sortBy"] = "Last *"
ts_panel("Loaded chunks",
         targets(tgt('sum by (server_port, name) (mc_dimension_chunks_loaded)', ":{{server_port}} {{name}}")),
         8, 8, h=8, fill=15, mn=0, legend_calcs=("lastNotNull", "max"), decimals=0, desc="Per dimension (mod).")
ts_panel("Tick time per dimension",
         targets(tgt('1000 * sum by (server_port, name) (rate(mc_dimension_tick_seconds_sum[5m])) '
                     '/ sum by (server_port, name) (rate(mc_dimension_tick_seconds_count[5m]))', ":{{server_port}} {{name}}")),
         16, 8, h=8, unit="ms", fill=5, mn=0, legend_calcs=("mean", "max"),
         steps=[(None, "transparent"), (50, "red")], threshold_style="dashed",
         desc="Which dimension costs the most tick time (mod). Dashed line = 50 ms budget.")
y[0] += 8
ts_panel("JVM heap",
         targets(tgt(HEAP_USED, ":{{server_port}} used"), tgt(HEAP_MAX, ":{{server_port}} max")),
         0, 8, h=8, unit="bytes", fill=15, mn=0, legend_calcs=("lastNotNull", "max"),
         overrides=[ov_regex(".* max", {"custom.lineStyle": {"fill": "dash", "dash": [6, 6]}, "custom.fillOpacity": 0})],
         desc="Java heap in use vs. max (mod). A sawtooth is normal garbage collection.")
ts_panel("Garbage collection time",
         targets(tgt('sum by (server_port, gc) (rate(jvm_gc_collection_seconds_sum{job="minecraft_mod"}[5m]))', ":{{server_port}} {{gc}}")),
         8, 8, h=8, unit="percentunit", fill=10, mn=0, legend_calcs=("mean", "max"),
         desc="Share of time spent in GC (mod). Sustained high values cause lag spikes.")
table("Players online now",
      targets(tgt('mc_player_list', instant=True, fmt="table")),
      16, 8, 8,
      [{"id": "organize", "options": {
          "excludeByName": {"Time": True, "__name__": True, "job": True, "instance": True, "server_host": True,
                            "id": True, "Value": True},
          "indexByName": {"name": 0, "server_port": 1},
          "renameByName": {"name": "Player", "server_port": "Server (port)"}}}],
      desc="From the metrics mod.")
y[0] += 8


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
    "tags": ["unraid", "homelab", "minecraft", "intel-arc"],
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
NIC = 'job="node",device=~"br[0-9]+|bond[0-9]+|eth[0-9]+"'
NET_RX = f'max(rate(node_network_receive_bytes_total{{{NIC}}}[$__rate_interval]))'
NET_TX = f'max(rate(node_network_transmit_bytes_total{{{NIC}}}[$__rate_interval]))'
K10 = ('node_hwmon_temp_celsius{job="node"} * on(chip) group_left(chip_name) '
       'node_hwmon_chip_names{job="node",chip_name="k10temp"}')
K10_LABELED = f'({K10}) * on(chip, sensor) group_left(label) node_hwmon_sensor_label{{job="node"}}'
GPU_POWER = ('igpu_power_gpu or sum(rate(node_hwmon_energy_joule_total{job="node"}[$__rate_interval]) '
             f'{ARC_HW})')
ARRAY_PCT = ('100 * (1 - node_filesystem_avail_bytes{job="node",mountpoint="/mnt/user"} '
             '/ node_filesystem_size_bytes{job="node",mountpoint="/mnt/user"})')
DISK_TEMP = ('smartctl_device_temperature{temperature_type="current"} '
             '* on(device) group_left(model_name) smartctl_device')
CT_CPU = f'sum by (name) (rate(container_cpu_usage_seconds_total{{job="cadvisor",name!=""}}[$__rate_interval])) * 100 / {CORES}'
CT_MEM = 'sum by (name) (container_memory_working_set_bytes{job="cadvisor",name!=""})'

# ---- row 1: gauges + live network
GH = 5
gauge("CPU", targets(tgt(CPU_PCT)), 0, 3, h=GH)
gauge("CPU temp", targets(tgt(f'max({K10})')), 3, 3, h=GH, unit="celsius", steps=TEMP, mx=100)
panels[-1]["description"] = "Ryzen Tctl (k10temp). The 'Temperatures' graph below splits Tctl and the core die."
gauge("RAM", targets(tgt(MEM_PCT)), 6, 3, h=GH)
gauge("GPU", targets(tgt(GPU_BUSY)), 9, 3, h=GH)
panels[-1]["description"] = "Busiest engine of the Arc A310 (Quick Sync shows up here when transcoding)."
gauge("GPU power", targets(tgt(GPU_POWER)), 12, 3, h=GH, unit="watt", mx=75,
      steps=[(None, "green"), (50, "yellow"), (65, "red")])
panels[-1]["description"] = "Arc A310 board power (max 75 W)."
gauge("Array used", targets(tgt(ARRAY_PCT)), 15, 3, h=GH, steps=[(None, "green"), (80, "yellow"), (92, "red")])
ts_panel("Network", targets(tgt(NET_RX, "↓ download"), tgt(f'-{NET_TX}', "↑ upload")),
         18, 6, h=GH, unit="Bps", fill=25, legend="list",
         overrides=[ov("↓ download", {"color": {"mode": "fixed", "fixedColor": "green"}}),
                    ov("↑ upload", {"color": {"mode": "fixed", "fixedColor": "blue"}})])
y[0] += GH

# ---- row 2: load, temperatures, storage
ts_panel("CPU · RAM · GPU", targets(tgt(CPU_PCT, "CPU"), tgt(MEM_PCT, "RAM"), tgt(GPU_BUSY, "GPU")),
         0, 8, h=8, unit="percent", mn=0, mx=100, fill=15, legend_calcs=("mean", "max"),
         overrides=[ov("CPU", {"color": {"mode": "fixed", "fixedColor": "blue"}}),
                    ov("RAM", {"color": {"mode": "fixed", "fixedColor": "purple"}}),
                    ov("GPU", {"color": {"mode": "fixed", "fixedColor": "orange"}})])
ts_panel("Temperatures",
         targets(tgt(K10_LABELED, "CPU {{label}}"),
                 tgt(f'max(node_hwmon_temp_celsius{{job="node"}} {ARC_HW})', "GPU"),
                 tgt(DISK_TEMP, "{{device}} {{model_name}}")),
         8, 8, h=8, unit="celsius", fill=0, legend_calcs=("lastNotNull", "max"), steps=TEMP,
         desc="CPU: Tctl = package, Tccd1 = core die. Disks: from SMART (sleeping disks pause their line).")
def disk(expr):
    """Same label set (disk, fstype) for every column so Grafana merges them into one row per disk."""
    return f'max by (disk, fstype) (label_replace({expr}, "disk", "$1", "mountpoint", "/mnt/(.*)"))'


stat("Disks & pools – used",
     targets(tgt(disk(f'100 * (1 - node_filesystem_avail_bytes{{{REAL_FS}}} / node_filesystem_size_bytes{{{REAL_FS}}})'),
                 "{{disk}}")),
     16, 8, h=8, unit="percent", decimals=0, color_mode="background",
     steps=[(None, "green"), (80, "#EAB839"), (92, "red")],
     desc="Used space per array disk and pool; the sparkline is the trend over the selected time range.")
panels[-1]["options"].update({"textMode": "value_and_name", "colorMode": "background", "graphMode": "area",
                              "orientation": "auto", "wideLayout": True, "justifyMode": "center",
                              "text": {"titleSize": 14, "valueSize": 30}})
panels[-1]["fieldConfig"]["defaults"]["color"] = {"mode": "thresholds"}
y[0] += 8

# ---- row 3: disk history
PHYS = 'job="node",device=~"sd[a-z]+|nvme[0-9]+n[0-9]+"'
DISK_IO = (f'sum by (device) (rate(node_disk_read_bytes_total{{{PHYS}}}[$__rate_interval]) '
           f'+ rate(node_disk_written_bytes_total{{{PHYS}}}[$__rate_interval]))')
# add the drive model when SMART knows the device; keep the plain series otherwise
DISK_IO_NAMED = (f'({DISK_IO} * on(device) group_left(model_name) max by (device, model_name) (smartctl_device)) '
                 f'or ({DISK_IO} unless on(device) smartctl_device)')
ts_panel("Disk usage history",
         targets(tgt(disk(f'100 * (1 - node_filesystem_avail_bytes{{{REAL_FS}}} / node_filesystem_size_bytes{{{REAL_FS}}})'),
                     "{{disk}}")),
         0, 12, h=8, unit="percent", fill=8, mn=0, mx=100, legend_calcs=("lastNotNull", "max"), legend_place="right",
         steps=[(None, "transparent"), (80, "#EAB839"), (92, "red")], threshold_style="dashed",
         desc="Used % per disk/pool over time. Dashed lines: 80 % and 92 %.")
panels[-1]["options"]["legend"]["sortBy"] = "Last *"
panels[-1]["options"]["legend"]["sortDesc"] = True
ts_panel("Disk activity (read + write)",
         targets(tgt(DISK_IO_NAMED, "{{device}} {{model_name}}")),
         12, 12, h=8, unit="Bps", fill=12, mn=0, legend_calcs=("mean", "max"), legend_place="right",
         desc="Throughput per physical drive. Flat zero = idle or spun down.")
y[0] += 8

# ---- row 4: containers
ts_panel("Top containers – CPU", targets(tgt(f'topk(8, {CT_CPU})', "{{name}}")),
         0, 12, h=8, unit="percent", fill=12, mn=0, legend_calcs=("mean", "max"), legend_place="right",
         desc="% of the whole CPU (all threads), same scale as the CPU gauge.")
ts_panel("Top containers – memory", targets(tgt(f'topk(8, {CT_MEM})', "{{name}}")),
         12, 12, h=8, unit="bytes", fill=12, mn=0, legend_calcs=("lastNotNull", "max"), legend_place="right")
panels[-1]["options"]["legend"]["sortBy"] = "Last *"
panels[-1]["options"]["legend"]["sortDesc"] = True
y[0] += 8

# ---- row 5: Minecraft tiles (keyed by port only, so renamed hosts/versions never show twice)
MC = 'server_host=~".*"'
BYP = 'max by (server_port)'


def mc_tiles(title, expr, legend, x, w, instant=False, **kw):
    stat(title, targets(tgt(expr, legend, instant=instant)), x, w, h=5, **kw)
    panels[-1]["options"].update({"textMode": "value_and_name", "orientation": "horizontal", "wideLayout": True,
                                  "justifyMode": "auto", "text": {"titleSize": 13, "valueSize": 24}})


# status: instant query, so an old version label from earlier in the time range can't add a second tile
mc_tiles("Minecraft servers", 'max by (server_port, server_version) (minecraft_status_healthy)',
         ":{{server_port}}  {{server_version}}", 0, 6, instant=True,
         graph=False, color_mode="background", mappings=UPDOWN, steps=[(None, "red"), (1, "green")])
mc_tiles("TPS", f'{BYP} ({TPS_ANY})', ":{{server_port}}", 6, 5, decimals=1,
         steps=[(None, "red"), (15, "#EAB839"), (19, "green")])
panels[-1]["description"] = "Ticks per second (20 = perfect). From the metrics mod, or RCON as fallback."
mc_tiles("Players", f'{BYP} (minecraft_status_players_online_count)', ":{{server_port}}", 11, 4, decimals=0,
         steps=[(None, "blue")])
mc_tiles("Memory", f'{BYP} (minecraft_process_resident_memory_bytes)', ":{{server_port}}", 15, 5, unit="bytes",
         decimals=1, steps=[(None, "purple")])
mc_tiles("CPU", f'{BYP} ({MC_CPU})', ":{{server_port}}", 20, 4, unit="percent", decimals=0,
         steps=[(None, "green"), (50, "#EAB839"), (80, "red")])
panels[-1]["description"] = "% of the whole CPU used by each server's Java process."
y[0] += 5

# ---- row 6: Minecraft history
ts_panel("TPS history", targets(tgt(f'{BYP} ({TPS_ANY})', ":{{server_port}}")),
         0, 6, h=8, mn=0, mx=21, fill=12, legend_calcs=("mean", "min"), decimals=1,
         steps=[(None, "transparent"), (15, "orange")], threshold_style="dashed",
         desc="20 = perfect. Dashed line = 15 TPS.")
ts_panel("Tick time (MSPT)", targets(tgt(f'{BYP} ({MSPT_ANY})', ":{{server_port}}")),
         6, 6, h=8, unit="ms", mn=0, fill=12, legend_calcs=("mean", "max"),
         steps=[(None, "transparent"), (50, "red")], threshold_style="dashed",
         desc="Milliseconds per tick. Above the dashed 50 ms line the server can't hold 20 TPS.")
ts_panel("Players history", targets(tgt(f'{BYP} (minecraft_status_players_online_count)', ":{{server_port}}")),
         12, 4, h=8, mn=0, fill=20, legend_calcs=("lastNotNull", "max"), decimals=0)
panels[-1]["fieldConfig"]["defaults"]["custom"]["lineInterpolation"] = "stepAfter"
ts_panel("Memory history", targets(tgt(f'{BYP} (minecraft_process_resident_memory_bytes)', ":{{server_port}}")),
         16, 4, h=8, unit="bytes", mn=0, fill=15, legend_calcs=("lastNotNull", "max"))
ts_panel("CPU history", targets(tgt(f'{BYP} ({MC_CPU})', ":{{server_port}}")),
         20, 4, h=8, unit="percent", mn=0, fill=12, legend_calcs=("mean", "max"))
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
