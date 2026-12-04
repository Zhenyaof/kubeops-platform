#!/usr/bin/env bash
set -Eeuo pipefail

NS="${HPA_NAMESPACE:-kubeops}"
DEPLOY="${HPA_DEPLOYMENT:-kubeops-backend}"
HPA="${HPA_NAME:-kubeops-backend}"
SELECTOR="app.kubernetes.io/name=kubeops-backend"

MIN=1
MAX=3
TARGET=70
LOAD_SECONDS="${HPA_LOAD_SECONDS:-180}"
UP_TIMEOUT="${HPA_SCALE_UP_TIMEOUT:-240}"
DOWN_TIMEOUT="${HPA_SCALE_DOWN_TIMEOUT:-900}"
POLL="${HPA_POLL_INTERVAL:-10}"
MODE="${1:---dry-run}"
LOAD_PID=""

fail() {
    echo "ERROR: $*" >&2
    exit 1
}

get_hpa() {
    kubectl get hpa "$HPA" -n "$NS" -o "jsonpath=$1"
}

get_deploy() {
    kubectl get deployment "$DEPLOY" -n "$NS" -o "jsonpath=$1"
}

cleanup() {
    if [[ -n "$LOAD_PID" ]] && kill -0 "$LOAD_PID" 2>/dev/null; then
        kill "$LOAD_PID" 2>/dev/null || true
        wait "$LOAD_PID" 2>/dev/null || true
    fi
}
trap cleanup EXIT

check_health() {
    local pod ready
    local found=0
    local pods

    pods="$(kubectl get pods -n "$NS" -l "$SELECTOR" \
        -o jsonpath='{range .items[*]}{.metadata.name}{"\n"}{end}')"

    [[ -n "$pods" ]] || return 1

    while IFS= read -r pod; do
        [[ -n "$pod" ]] || continue
        ready="$(kubectl get pod "$pod" -n "$NS" \
            -o jsonpath='{.status.containerStatuses[0].ready}')"

        [[ "$ready" == "true" ]] || return 1

        kubectl exec -n "$NS" "$pod" -c backend -- python -c \
            'import urllib.request; r=urllib.request.urlopen("http://127.0.0.1:8000/health",timeout=5); assert r.status == 200' \
            >/dev/null || return 1

        found=1
    done <<< "$pods"

    [[ "$found" == "1" ]]
}

[[ "$MODE" == "--run" || "$MODE" == "--dry-run" ]] ||
    fail "Usage: $0 [--dry-run|--run]"

command -v kubectl >/dev/null || fail "kubectl is required"

actual_min="$(get_hpa '{.spec.minReplicas}')"
actual_max="$(get_hpa '{.spec.maxReplicas}')"
actual_target="$(get_hpa '{.spec.metrics[0].resource.target.averageUtilization}')"

[[ "$actual_min" == "$MIN" ]] || fail "Expected minReplicas=$MIN, got $actual_min"
[[ "$actual_max" == "$MAX" ]] || fail "Expected maxReplicas=$MAX, got $actual_max"
[[ "$actual_target" == "$TARGET" ]] || fail "Expected CPU target=$TARGET, got $actual_target"

kubectl top pods -n "$NS" >/dev/null || fail "Pod metrics unavailable"
check_health || fail "Backend health check failed"

echo "HPA configuration and backend health verified."
echo "CPU target: ${TARGET}% | Replicas: ${MIN}-${MAX}"

if [[ "$MODE" == "--dry-run" ]]; then
    echo "DRY RUN: no CPU load or scaling test started."
    echo "Use --run to execute the controlled test."
    exit 0
fi

initial="$(get_deploy '{.spec.replicas}')"
[[ "$initial" == "$MIN" ]] ||
    fail "Expected initial replicas=$MIN, got $initial. Wait for scale-down first."

LOAD_CODE="import time; deadline=time.monotonic()+${LOAD_SECONDS}; x=1
while time.monotonic()<deadline:
    x=(x*1664525+1013904223)&0xffffffff"

echo "Starting bounded CPU load for ${LOAD_SECONDS}s..."

kubectl exec -n "$NS" "deployment/$DEPLOY" -c backend \
    -- python -c "$LOAD_CODE" &
LOAD_PID=$!

echo "Waiting for scale-up to $MAX replicas..."
deadline=$((SECONDS + UP_TIMEOUT))
scaled_up=0

while (( SECONDS < deadline )); do
    desired="$(get_hpa '{.status.desiredReplicas}')"
    spec="$(get_deploy '{.spec.replicas}')"
    ready="$(get_deploy '{.status.readyReplicas}')"

    desired="${desired:-0}"
    spec="${spec:-0}"
    ready="${ready:-0}"

    echo "HPA desired=$desired | Deployment replicas=$spec | Ready=$ready"

    if (( desired >= MAX && spec >= MAX && ready >= MAX )); then
        scaled_up=1
        break
    fi

    if ! kill -0 "$LOAD_PID" 2>/dev/null; then
        wait "$LOAD_PID" || true
        LOAD_PID=""
        fail "CPU load ended before scale-up completed."
    fi

    sleep "$POLL"
done

[[ "$scaled_up" == "1" ]] || fail "Scale-up timeout."

echo "Scale-up successful. Waiting for bounded CPU load to finish..."
wait "$LOAD_PID"
LOAD_PID=""

check_health || fail "Backend health failed after scale-up."

echo "Waiting for automatic scale-down to $MIN replicas..."
deadline=$((SECONDS + DOWN_TIMEOUT))
scaled_down=0

while (( SECONDS < deadline )); do
    desired="$(get_hpa '{.status.desiredReplicas}')"
    spec="$(get_deploy '{.spec.replicas}')"
    ready="$(get_deploy '{.status.readyReplicas}')"

    desired="${desired:-0}"
    spec="${spec:-0}"
    ready="${ready:-0}"

    echo "HPA desired=$desired | Deployment replicas=$spec | Ready=$ready"

    if (( desired == MIN && spec == MIN && ready == MIN )); then
        scaled_down=1
        break
    fi

    sleep "$POLL"
done

[[ "$scaled_down" == "1" ]] || fail "Scale-down timeout."

check_health || fail "Final backend health check failed."

echo "PASS: HPA scale-up, scale-down and backend health verified."
