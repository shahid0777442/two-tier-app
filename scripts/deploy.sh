#!/usr/bin/env bash
# Creates the KIND cluster (if missing) and deploys both tiers.
# Usage: export MYSQL_ROOT_PASSWORD='choose-a-password'; ./scripts/deploy.sh
set -euo pipefail
: "${MYSQL_ROOT_PASSWORD:?Set MYSQL_ROOT_PASSWORD first}"
cd "$(dirname "$0")/.."

kind get clusters | grep -qx two-tier-cluster || \
  kind create cluster --name two-tier-cluster --config k8s/kind-config.yaml

kubectl apply -f k8s/namespaces/

# Secrets are namespace-scoped, so create one in each namespace.
for ns in mysql-db flask-app; do
  kubectl create secret generic mysql-secret -n "$ns" \
    --from-literal=password="$MYSQL_ROOT_PASSWORD" \
    --dry-run=client -o yaml | kubectl apply -f -
done

kubectl apply -f k8s/mysql-db/pvc.yaml -f k8s/mysql-db/deployment.yaml -f k8s/mysql-db/service.yaml
kubectl rollout status deploy/mysql -n mysql-db --timeout=180s

kubectl apply -f k8s/flask-app/
kubectl rollout status deploy/flask-deployment -n flask-app --timeout=180s

kubectl get pods,svc -n flask-app
kubectl get pods,svc -n mysql-db
echo "App: http://<EC2_PUBLIC_IP>:30080"
