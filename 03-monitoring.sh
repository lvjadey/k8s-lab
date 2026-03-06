#!/usr/bin/env bash
set -euo pipefail

helm repo add prometheus-community https://prometheus-community.github.io/helm-charts
helm repo update

helm upgrade --install monitoring prometheus-community/kube-prometheus-stack \
  --namespace monitoring \
  --create-namespace \
  --set grafana.adminUser=admin \
  --set grafana.adminPassword=admin123456 \
  --set grafana.service.type=ClusterIP

kubectl get pods -n monitoring
kubectl rollout status deployment/monitoring-grafana -n monitoring --timeout=300s
kubectl get svc -n monitoring
