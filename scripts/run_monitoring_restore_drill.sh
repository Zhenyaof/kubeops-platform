#!/usr/bin/env bash
set -Eeuo pipefail

ROOT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
NAMESPACE="monitoring-restore-drill"
JOB="monitoring-pvc-restore"
BACKUP_DIR="${1:-/mnt/hgfs/KubeOpsBackups/monitoring-pvc-data-20261211T155852Z}"

BACKUP_DIR="$(realpath "$BACKUP_DIR")"

if ! mountpoint -q /mnt/hgfs; then
    echo "ERROR: VMware shared folder is not mounted."
    exit 1
fi

for component in prometheus grafana loki alertmanager; do
    if [[ ! -f "$BACKUP_DIR/${component}-data.tar.gz" ]]; then
        echo "ERROR: Missing archive for $component."
        exit 1
    fi
done

(
    cd "$BACKUP_DIR"
    sha256sum -c SHA256SUMS
)

if kubectl get namespace "$NAMESPACE" >/dev/null 2>&1; then
    echo "ERROR: Restore namespace already exists."
    exit 1
fi

ORIGINAL_PVCS="$(
    kubectl get pvc -n monitoring \
      -o jsonpath='{range .items[*]}{.metadata.name}={.spec.volumeName}{"\n"}{end}' |
      sort
)"

ORIGINAL_DEPLOYMENTS="$(
    kubectl get deployments -n monitoring \
      -o jsonpath='{range .items[*]}{.metadata.name}={.spec.replicas}{"\n"}{end}' |
      sort
)"

kubectl apply -f "$ROOT_DIR/deploy/disaster-recovery/restore-drill/test-pvcs.yaml"

JOB_MANIFEST="$(mktemp)"
trap 'rm -f "$JOB_MANIFEST"' EXIT

BACKUP_DIR="$BACKUP_DIR" \
TEMPLATE="$ROOT_DIR/deploy/disaster-recovery/restore-drill/restore-job.yaml.tpl" \
OUTPUT="$JOB_MANIFEST" \
python3 - <<'PY'
import json
import os
from pathlib import Path

template = Path(os.environ["TEMPLATE"]).read_text()
backup_dir = json.dumps(os.environ["BACKUP_DIR"])
rendered = template.replace("__BACKUP_DIR_QUOTED__", backup_dir)

if "__BACKUP_DIR_QUOTED__" in rendered:
    raise SystemExit("Unresolved backup directory placeholder.")

Path(os.environ["OUTPUT"]).write_text(rendered)
PY

kubectl apply -f "$JOB_MANIFEST"

echo "Waiting for restore Job..."

if ! kubectl wait \
    --for=condition=complete \
    "job/$JOB" \
    -n "$NAMESPACE" \
    --timeout=65m; then

    echo "ERROR: Restore Job did not complete successfully."
    kubectl get pods -n "$NAMESPACE" -o wide || true
    kubectl describe job "$JOB" -n "$NAMESPACE" || true
    kubectl logs "job/$JOB" -n "$NAMESPACE" || true
    exit 1
fi

echo "===== RESTORE JOB LOGS ====="
kubectl logs "job/$JOB" -n "$NAMESPACE"

echo "===== TEST PVC STATUS ====="
kubectl get pvc -n "$NAMESPACE"

echo "===== TEST PV STATUS ====="
kubectl get pv \
    -o custom-columns='NAME:.metadata.name,CLAIM:.spec.claimRef.name,NAMESPACE:.spec.claimRef.namespace,STATUS:.status.phase' |
    grep -E 'NAME|monitoring-restore-drill' || true

echo "===== VERIFY ORIGINAL PVC STATE ====="

AFTER_PVCS="$(
    kubectl get pvc -n monitoring \
      -o jsonpath='{range .items[*]}{.metadata.name}={.spec.volumeName}{"\n"}{end}' |
      sort
)"

AFTER_DEPLOYMENTS="$(
    kubectl get deployments -n monitoring \
      -o jsonpath='{range .items[*]}{.metadata.name}={.spec.replicas}{"\n"}{end}' |
      sort
)"

if [[ "$ORIGINAL_PVCS" != "$AFTER_PVCS" ]]; then
    echo "ERROR: Original PVC inventory changed."
    diff -u <(printf '%s\n' "$ORIGINAL_PVCS") <(printf '%s\n' "$AFTER_PVCS") || true
    exit 1
fi

if [[ "$ORIGINAL_DEPLOYMENTS" != "$AFTER_DEPLOYMENTS" ]]; then
    echo "ERROR: Original Deployment replica counts changed."
    diff -u <(printf '%s\n' "$ORIGINAL_DEPLOYMENTS") <(printf '%s\n' "$AFTER_DEPLOYMENTS") || true
    exit 1
fi

echo "ORIGINAL_PVC_STATE=UNCHANGED"
echo "ORIGINAL_DEPLOYMENT_REPLICAS=UNCHANGED"
echo "RESTORE_DRILL=SUCCESS"
echo "Test resources retained in namespace $NAMESPACE for inspection."
