FROM prom/prometheus:latest

LABEL org.opencontainers.image.source="https://github.com/BrammekeTV/sanctorium-monitor" \
      org.opencontainers.image.description="Prometheus with the Sanctorium scrape config baked in"

COPY prometheus.yml /etc/prometheus/prometheus.yml
