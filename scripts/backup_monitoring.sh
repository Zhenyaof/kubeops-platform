#!/usr/bin/env bash
set -Eeuo pipefail

NAMESPACE="monitoring"
BACKUP_ROOT="${KUBEOPS_BACKUP_ROOT:-/mnt/hgfs/KubeOpsBackups}"
RETENTION_DAYS="${RETENTION_DAYS:-14}"
SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
CONFIRM=0

for arg in "$@"; do
    case "$arg" in
        --yes) CONFIRM=1 ;;
        --help)
            echo "Usage: backup_monitoring.sh [--yes]"
            exit 0
            ;;
        *)
            echo "Unknown argument: $arg"
            exit 2
            ;;
    esac
done

if [[ ! -d /mnt/hgfs ]] || ! mountpoint -q /mnt/hgfs; then
    echo "ERROR: VMware shared folder is not mounted."
    exit 1
fi

if [[ ! -d "$BACKUP_ROOT" || ! -w "$BACKUP_ROOT" ]]; then
    echo "ERROR: Backup destination is unavailable: $BACKUP_ROOT"
    exit 1
fi

if [[ "$CONFIRM" != 1 ]]; then
    if [[ ! -t 0 ]]; then
        echo "Non-interactive execution requires --yes."
        exit 2
    fi

    echo "This backup temporarily stops four monitoring deployments."
    read -r -p "Type BACKUP to continue: " answer
    [[ "$answer" == "BACKUP" ]] || exit 0
fi

command -v kubectl >/dev/null
command -v tar >/dev/null
command -v sha256sum >/dev/null
command -v python3 >/dev/null

SUDO=()
if (( EUID != 0 )); then
    SUDO=(sudo)
    sudo -v
fi

COMPONENTS=(prometheus grafana loki alertmanager)

declare -A PVC_NAMES=(
    [prometheus]="prometheus-data"
    [grafana]="grafana-data"
    [loki]="loki-data"
    [alertmanager]="alertmanager-data"
)

declare -A REPLICAS=()
declare -A SELECTORS=()
declare -A DATA_PATHS=()

BACKUP_DIR="$BACKUP_ROOT/kubeops-monitoring-$(date -u +%Y%m%dT%H%M%SZ)"
mkdir -p "$BACKUP_DIR"

RESTORE_NEEDED=0

restore_deployments() {
    local failed=0 d count

    echo "Restoring monitoring deployments..."

    for d in "${COMPONENTS[@]}"; do
        count="${REPLICAS[$d]}"
        if ! kubectl scale "deployment/$d" \
            -n "$NAMESPACE" --replicas="$count"; then
            failed=1
        fi
    done

    for d in "${COMPONENTS[@]}"; do
        count="${REPLICAS[$d]}"
        if (( count > 0 )); then
            if ! kubectl rollout status "deployment/$d" \
                -n "$NAMESPACE" --timeout=180s; then
                failed=1
            fi
        fi
    done

    if (( failed == 0 )); then
        RESTORE_NEEDED=0
        echo "All original deployment replica counts restored."
        return 0
    fi

    echo "ERROR: One or more deployments need attention."
    return 1
}

cleanup() {
    local rc=$?
    trap - EXIT

    if [[ "$RESTORE_NEEDED" == 1 ]]; then
        echo "Backup interrupted or failed. Attempting workload recovery..."
        restore_deployments || true
    fi

    exit "$rc"
}

trap cleanup EXIT

echo "Collecting original deployment configuration..."

for d in "${COMPONENTS[@]}"; do
    REPLICAS[$d]=$(kubectl get deployment "$d" -n "$NAMESPACE" \
        -o jsonpath='{.spec.replicas}')

    REPLICAS[$d]=${REPLICAS[$d]:-1}

    SELECTORS[$d]=$(kubectl get deployment "$d" -n "$NAMESPACE" -o json |
        python3 -c '
import json,sys
labels=json.load(sys.stdin)["spec"]["selector"]["matchLabels"]
print(",".join(f"{k}={v}" for k,v in labels.items()))
')

    pvc="${PVC_NAMES[$d]}"
    pv=$(kubectl get pvc "$pvc" -n "$NAMESPACE" \
        -o jsonpath='{.spec.volumeName}')

    path=$(kubectl get pv "$pv" \
        -o jsonpath='{.spec.hostPath.path}')

    if [[ -z "$path" ]]; then
        path=$(kubectl get pv "$pv" \
            -o jsonpath='{.spec.local.path}')
    fi

    if [[ -z "$path" || ! -d "$path" ]]; then
        echo "ERROR: Cannot resolve storage path for $pvc."
        exit 1
    fi

    DATA_PATHS[$d]="$path"

    printf '%s: replicas=%s, PVC=%s\n' \
        "$d" "${REPLICAS[$d]}" "$pvc"
done

echo "Backing up Git and Kubernetes configuration..."

git -C "$REPO_ROOT" bundle create \
    "$BACKUP_DIR/kubeops-platform.bundle" --all

git -C "$REPO_ROOT" status --short --branch \
    > "$BACKUP_DIR/git-status.txt"

git -C "$REPO_ROOT" log -1 --format='%H%n%cs%n%s' \
    > "$BACKUP_DIR/git-version.txt"

kubectl config current-context > "$BACKUP_DIR/kubernetes-context.txt"

kubectl get namespace kubeops -o yaml \
    > "$BACKUP_DIR/namespace-kubeops.yaml"

kubectl get deployments,services,hpa,pvc,serviceaccounts \
    -n kubeops -o yaml > "$BACKUP_DIR/kubeops-resources.yaml"

kubectl get deployments,statefulsets,daemonsets,services,configmaps,pvc,serviceaccounts \
    -n monitoring -o yaml > "$BACKUP_DIR/monitoring-resources.yaml"

kubectl get pvc -n monitoring -o yaml \
    > "$BACKUP_DIR/persistent-volume-claims.yaml"

: > "$BACKUP_DIR/persistent-volumes.yaml"

for d in "${COMPONENTS[@]}"; do
    pv=$(kubectl get pvc "${PVC_NAMES[$d]}" -n "$NAMESPACE" \
        -o jsonpath='{.spec.volumeName}')
    kubectl get pv "$pv" -o yaml \
        >> "$BACKUP_DIR/persistent-volumes.yaml"
done

kubectl get clusterrole fastapi-cluster-reader -o yaml \
    > "$BACKUP_DIR/fastapi-clusterrole.yaml"

kubectl get clusterrolebinding fastapi-cluster-reader-binding -o yaml \
    > "$BACKUP_DIR/fastapi-clusterrolebinding.yaml"

kubectl get applications.argoproj.io -n argocd -o yaml \
    > "$BACKUP_DIR/argocd-applications.yaml"

{
    echo "Backup time (UTC): $(date -u -Is)"
    echo "Namespace: $NAMESPACE"
    echo "Retention days: $RETENTION_DAYS"
    for d in "${COMPONENTS[@]}"; do
        echo "$d replicas: ${REPLICAS[$d]}"
    done
} > "$BACKUP_DIR/backup-info.txt"

echo "Stopping monitoring storage deployments..."

RESTORE_NEEDED=1

for d in "${COMPONENTS[@]}"; do
    kubectl scale "deployment/$d" \
        -n "$NAMESPACE" --replicas=0
done

for d in "${COMPONENTS[@]}"; do
    selector="${SELECTORS[$d]}"
    echo "Waiting for $d Pods to stop..."

    stopped=0
    for attempt in $(seq 1 90); do
        remaining=$(kubectl get pods -n "$NAMESPACE" \
            -l "$selector" -o name)

        if [[ -z "$remaining" ]]; then
            stopped=1
            break
        fi

        sleep 2
    done

    if (( stopped == 0 )); then
        echo "ERROR: Pods for $d did not stop in time."
        exit 1
    fi
done

echo "Creating consistent offline data archives..."

for d in "${COMPONENTS[@]}"; do
    echo "Backing up $d..."

    "${SUDO[@]}" tar --numeric-owner --xattrs --acls \
        -czf "$BACKUP_DIR/${d}-data.tar.gz" \
        -C "${DATA_PATHS[$d]}" .
done

echo "Restoring monitoring workloads..."
restore_deployments

echo "Generating checksums..."

cd "$BACKUP_DIR"

find . -maxdepth 1 -type f ! -name SHA256SUMS -print0 |
    sort -z |
    xargs -0 sha256sum > SHA256SUMS

sha256sum -c SHA256SUMS

echo "Applying 14-day retention to automated backups only..."

find "$BACKUP_ROOT" \
    -mindepth 1 -maxdepth 1 \
    -type d -name 'kubeops-monitoring-*' \
    -mtime +"$RETENTION_DAYS" \
    -print -exec rm -rf -- {} +

echo
echo "BACKUP COMPLETED"
echo "Location: $BACKUP_DIR"
du -sh "$BACKUP_DIR"
