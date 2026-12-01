FROM grafana/grafana-oss:latest

LABEL org.opencontainers.image.source="https://github.com/BrammekeTV/sanctorium-monitor" \
      org.opencontainers.image.description="Grafana with the Sanctorium dashboard and Prometheus datasource pre-provisioned"

COPY provisioning /etc/grafana/provisioning
COPY dashboards /etc/grafana/dashboards

ENV GF_DASHBOARDS_DEFAULT_HOME_DASHBOARD_PATH=/etc/grafana/dashboards/sanctorium.json \
    GF_USERS_ALLOW_SIGN_UP=false \
    GF_ANALYTICS_REPORTING_ENABLED=false
