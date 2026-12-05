
#!/usr/bin/env bash
set -Eeuo pipefail

NS="${HPA_NAMESPACE:-kubeops}"
DEPLOY="${HPA_DEPLOYMENT:-kubeops-backend}"
HPA="${HPA_NAME:-kubeops-backend}"
SELECTOR="${HPA_POD_SELECTOR:-app.kubernetes.io/name=kubeops-backend}"
CONTAINER="${HPA_CONTAINER:-backend}"
PYTHON_BIN="${HPA_PYTHON_BIN:-python}"

MIN="${HPA_MIN_REPLICAS:-1}"
MAX="${HPA_MAX_REPLICAS:-3}"
TARGET="${HPA_CPU_TARGET:-70}"

LOAD_SECONDS="${HPA_LOAD_SECONDS:-180}"
UP_TIMEOUT="${HPA_SCALE_UP_TIMEOUT:-240}"
DOWN_TIMEOUT="${HPA_SCALE_DOWN_TIMEOUT:-900}"
POLL="${HPA_POLL_INTERVAL:-10}"

MODE="${1:---dry-run}"
LOAD_POD=""
REMOTE_LOAD_PID=""

fail() {
    echo "ERROR: $*" >&2
    exit 1
}

k() {
    kubectl --request-timeout=15s "$@"
}

get_hpa() {
    k get hpa "$HPA" -n "$NS" -o "jsonpath=$1"
}

get_deploy() {
    k get deployment "$DEPLOY" -n "$NS" -o "jsonpath=$1"
}

stop_load() {
    if [[ -n "$REMOTE_LOAD_PID" && -n "$LOAD_POD" ]]; then
        k exec -n "$NS" "$LOAD_POD" -c "$CONTAINER" -- \
            sh -c 'kill "$1" 2>/dev/null || true' \
            sh "$REMOTE_LOAD_PID" >/dev/null 2>&1 || true

        REMOTE_LOAD_PID=""
    fi
}

cleanup() {
    local exit_code=$?
    trap - EXIT
    stop_load
    exit "$exit_code"
}

trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

[[ "$MODE" == "--run" || "$MODE" == "--dry-run" ]] ||
    fail "Usage: $0 [--dry-run|--run]"

command -v kubectl >/dev/null ||
    fail "kubectl is required"

for value in LOAD_SECONDS UP_TIMEOUT DOWN_TIMEOUT POLL; do
    [[ "${!value}" =~ ^[1-9][0-9]*$ ]] ||
        fail "$value must be a positive integer"
done

actual_min="$(get_hpa '{.spec.minReplicas}')"
actual_min="${actual_min:-1}"

actual_max="$(get_hpa '{.spec.maxReplicas}')"
actual_target="$(get_hpa '{.spec.metrics[0].resource.target.averageUtilization}')"
actual_metric="$(get_hpa '{.spec.metrics[0].resource.name}')"
actual_deployment="$(get_hpa '{.spec.scaleTargetRef.name}')"

[[ "$actual_min" == "$MIN" ]] ||
    fail "Expected minReplicas=$MIN, got $actual_min"

[[ "$actual_max" == "$MAX" ]] ||
    fail "Expected maxReplicas=$MAX, got $actual_max"

[[ "$actual_target" == "$TARGET" ]] ||
    fail "Expected CPU target=$TARGET, got $actual_target"

[[ "$actual_metric" == "cpu" ]] ||
    fail "Expected CPU resource metric, got $actual_metric"

[[ "$actual_deployment" == "$DEPLOY" ]] ||
    fail "HPA does not target Deployment/$DEPLOY"

check_health() {
    local pods pod ready found=0

    pods="$(k get pods -n "$NS" -l "$SELECTOR" \
        -o 'jsonpath={range .items[*]}{.metadata.name}{"\n"}{end}')"

    [[ -n "$pods" ]] || return 1

    while IFS= read -r pod; do
        [[ -n "$pod" ]] || continue

        ready="$(k get pod "$pod" -n "$NS" \
            -o 'jsonpath={.status.containerStatuses[0].ready}')"

        [[ "$ready" == "true" ]] || return 1

        k exec -n "$NS" "$pod" -c "$CONTAINER" -- \
            "$PYTHON_BIN" -c \
            'import urllib.request; r=urllib.request.urlopen("http://127.0.0.1:8000/health",timeout=5); assert r.status == 200' \
            >/dev/null || return 1

        found=1
    done <<< "$pods"

    [[ "$found" == "1" ]]
}

echo "Checking HPA configuration and backend health..."

kubectl top pods -n "$NS" >/dev/null ||
    fail "Pod metrics unavailable"

check_health ||
    fail "Backend health check failed"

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

LOAD_POD="$(k get pods -n "$NS" -l "$SELECTOR" \
    -o 'jsonpath={.items[0].metadata.name}')"

[[ -n "$LOAD_POD" ]] ||
    fail "Could not identify a backend Pod for CPU load."

LOAD_CODE="$(printf '%s\n' \
    'import time' \
    "deadline = time.monotonic() + ${LOAD_SECONDS}" \
    'x = 1' \
    'while time.monotonic() < deadline:' \
    '    x = (x * 1664525 + 1013904223) & 0xffffffff')"

echo "Starting bounded CPU load in Pod $LOAD_POD..."

REMOTE_LOAD_PID="$(
    k exec -n "$NS" "$LOAD_POD" -c "$CONTAINER" -- \
        sh -c '
            command -v "$1" >/dev/null 2>&1 || exit 127
            "$1" -c "$2" </dev/null >/dev/null 2>&1 &
            echo $!
        ' sh "$PYTHON_BIN" "$LOAD_CODE"
)"

[[ "$REMOTE_LOAD_PID" =~ ^[0-9]+$ ]] ||
    fail "Could not obtain the remote CPU worker PID."

load_started=$SECONDS
load_deadline=$((load_started + LOAD_SECONDS))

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

    if (( SECONDS >= load_deadline )); then
        fail "CPU load duration ended before scale-up completed."
    fi

    if ! k exec -n "$NS" "$LOAD_POD" -c "$CONTAINER" -- \
        sh -c 'kill -0 "$1" 2>/dev/null' sh "$REMOTE_LOAD_PID" \
        >/dev/null 2>&1; then
        fail "Remote CPU load process terminated unexpectedly."
    fi

    sleep "$POLL"
done

[[ "$scaled_up" == "1" ]] ||
    fail "Scale-up timeout."

echo "Scale-up successful."

while (( SECONDS < load_deadline )); do
    remaining=$((load_deadline - SECONDS))
    sleep_for=$POLL

    (( sleep_for > remaining )) && sleep_for=$remaining

    echo "Bounded CPU load remaining: ${remaining}s"
    sleep "$sleep_for"
done

stop_load

check_health ||
    fail "Backend health failed after CPU load."

echo "CPU load completed. Waiting for automatic scale-down to $MIN replicas..."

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

[[ "$scaled_down" == "1" ]] ||
    fail "Scale-down timeout."

check_health ||
    fail "Final backend health check failed."

echo "PASS: HPA scale-up, scale-down and backend health verified."
