# Sanctorium monitor – all-in-one: Grafana + Prometheus + exporters in one container.
FROM prom/prometheus:latest             AS prometheus
FROM prom/node-exporter:latest          AS node
FROM gcr.io/cadvisor/cadvisor:latest    AS cadvisor
FROM prometheuscommunity/smartctl-exporter:latest AS smartctl
FROM ekofr/pihole-exporter:latest       AS pihole
FROM itzg/mc-monitor:latest             AS mcmonitor

FROM grafana/grafana-oss:latest-ubuntu

LABEL org.opencontainers.image.source="https://github.com/BrammekeTV/sanctorium-monitor" \
      org.opencontainers.image.description="All-in-one Grafana + Prometheus monitoring for Unraid (system, Intel Arc, SMART, Pi-hole, Minecraft)" \
      org.opencontainers.image.licenses="MIT"

USER root

RUN apt-get update \
 && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
      supervisor smartmontools intel-gpu-tools python3 musl ca-certificates \
 && rm -rf /var/lib/apt/lists/*

COPY --from=prometheus /bin/prometheus              /usr/local/bin/prometheus
COPY --from=node       /bin/node_exporter           /usr/local/bin/node_exporter
COPY --from=cadvisor   /usr/bin/cadvisor            /usr/local/bin/cadvisor
COPY --from=cadvisor   /usr/local/lib/libpfm.so.4   /usr/lib/x86_64-linux-musl/libpfm.so.4
COPY --from=smartctl   /bin/smartctl_exporter       /usr/local/bin/smartctl_exporter
COPY --from=pihole     /app/pihole-exporter         /usr/local/bin/pihole-exporter
COPY --from=mcmonitor  /mc-monitor                  /usr/local/bin/mc-monitor

COPY rootfs/ /
RUN chmod +x /usr/local/bin/sanctorium-start /usr/local/bin/intel-gpu-exporter /usr/local/bin/mc-extra-exporter \
 && sed -i 's/\r$//' /usr/local/bin/sanctorium-start /usr/local/bin/intel-gpu-exporter /usr/local/bin/mc-extra-exporter

ENV GRAFANA_PORT=3000 \
    PROMETHEUS_PORT=9090 \
    PROMETHEUS_RETENTION=30d \
    GRAFANA_ADMIN_USER=admin \
    GRAFANA_ADMIN_PASSWORD=changeme \
    HOST_ROOT=/rootfs \
    INTEL_GPU_DEVICE="" \
    PIHOLE_HOST="" PIHOLE_PORT=80 PIHOLE_PROTOCOL=http PIHOLE_PASSWORD="" \
    MC_JAVA_SERVERS="" MC_BEDROCK_SERVERS="" MC_RCON=""

VOLUME ["/data"]
EXPOSE 3000 9090
WORKDIR /usr/share/grafana
ENTRYPOINT ["/usr/local/bin/sanctorium-start"]
