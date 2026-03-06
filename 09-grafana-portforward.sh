#!/usr/bin/env bash
set -euo pipefail

echo "Grafana URL   : http://127.0.0.1:3000"
echo "Prometheus URL: http://127.0.0.1:9090"
echo "Grafana User  : admin"
echo "Grafana Pass  : admin123456"
echo

kubectl port-forward -n monitoring svc/monitoring-grafana 3000:80 >/tmp/grafana-pf.log 2>&1 &
GRAFANA_PF_PID=$!

kubectl port-forward -n monitoring svc/monitoring-kube-prometheus-prometheus 9090:9090 >/tmp/prom-pf.log 2>&1 &
PROM_PF_PID=$!

cleanup() {
  kill ${GRAFANA_PF_PID} ${PROM_PF_PID} >/dev/null 2>&1 || true
}
trap cleanup EXIT

echo "Port-forward running. Press Ctrl+C to stop."
wait
