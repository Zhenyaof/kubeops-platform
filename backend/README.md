# KubeOps Backend

FastAPI service that exposes read-only Kubernetes information for the KubeOps Platform.

Interactive docs: `http://127.0.0.1:8000/docs` (every endpoint lists its parameters, error responses and an example response).

## Endpoints

| Method | Endpoint | Description |
|---|---|---|
| GET | `/health` | Liveness check, does not call Kubernetes |
| GET | `/ready` | Readiness check, `503` when the Kubernetes API is unreachable |
| GET | `/metrics` | Prometheus metrics |
| GET | `/api/v1/cluster/pods` | Pods with readiness and restart counts |
| GET | `/api/v1/cluster/pods/{namespace}/{pod_name}` | One Pod with conditions and per-container state |
| GET | `/api/v1/cluster/pods/{namespace}/{pod_name}/logs` | Logs of one container |
| GET | `/api/v1/cluster/nodes` | Nodes |
| GET | `/api/v1/cluster/services` | Services |
| GET | `/api/v1/cluster/deployments` | Deployments with replica counts and rollout status |
| GET | `/api/v1/cluster/namespaces` | Namespaces |
| GET | `/api/v1/cluster/events` | Events, newest first |
| GET | `/api/v1/cluster/metrics/pods` | CPU and memory usage of Pods and their containers |
| GET | `/api/v1/cluster/metrics/nodes` | CPU and memory usage of Nodes, with % of allocatable |

### Query parameters

| Endpoint | Parameters |
|---|---|
| Pods, Services, Deployments | `namespace`, `limit`, `continue` |
| Nodes, Namespaces | `limit`, `continue` |
| Pod Logs | `container`, `tail_lines` (1 to 5000, default 100), `previous` |
| Events | `namespace`, `kind`, `name`, `type` (`Normal` / `Warning`), `limit` (1 to 1000, default 100) |
| Pod metrics | `namespace` |

All names are validated (lowercase DNS names, length limits). Invalid values return `422` before the Kubernetes API is called.

### Example requests

```bash
curl http://127.0.0.1:8000/ready
curl "http://127.0.0.1:8000/api/v1/cluster/pods?namespace=kubeops"
curl http://127.0.0.1:8000/api/v1/cluster/pods/kubeops/web-7d9f
curl "http://127.0.0.1:8000/api/v1/cluster/pods/kubeops/web-7d9f/logs?tail_lines=50&previous=true"
curl "http://127.0.0.1:8000/api/v1/cluster/events?namespace=kubeops&kind=Pod&name=web-7d9f&type=Warning"
```

With authentication enabled, add the key header:

```bash
curl -H "X-API-Key: $KUBEOPS_API_KEY" http://127.0.0.1:8000/api/v1/cluster/nodes
```

### Resource metrics

`/metrics/pods` and `/metrics/nodes` read current usage from metrics-server (`metrics.k8s.io`), like `kubectl top`. CPU is in millicores (`1000` = one core) and memory in bytes. Node percentages are relative to the Node's allocatable capacity, the part Pods may use after system reservations.

```json
{"name": "worker-01", "cpu_millicores": 350, "memory_bytes": 2147483648,
 "cpu_allocatable_millicores": 4000, "memory_allocatable_bytes": 8589934592,
 "cpu_percent": 8.8, "memory_percent": 25.0,
 "timestamp": "2026-12-13T10:00:00Z", "window": "20.04s"}
```

CPU is the average usage over the `window` ending at `timestamp`. Memory is the working set at the moment the metric was collected, not an average (metrics-server refreshes about every 15 seconds). For history and graphs, use Prometheus and Grafana. If metrics-server is not installed or not answering, both endpoints return `503`.

### Pagination

List endpoints accept `limit`. When more items exist, the response has an `X-Continue-Token` header. Send it back as `continue` to get the next page. The body stays a plain JSON list, so clients that don't paginate are not affected.

```bash
curl -i "http://127.0.0.1:8000/api/v1/cluster/pods?limit=100"
# X-Continue-Token: eyJ2IjoibWV0YS5rOHMuaW8vdjEi...
curl "http://127.0.0.1:8000/api/v1/cluster/pods?limit=100&continue=eyJ2IjoibWV0YS5rOHMuaW8vdjEi..."
```

Events are not paginated this way, because they are sorted newest first across the whole result. Use their `limit` instead.

## Error responses

Every error has the same JSON shape:

```json
{"detail": "Kubernetes cluster is unavailable"}
```

| Status | When |
|---|---|
| `400` | Kubernetes rejected the request, e.g. no previous container to read logs from |
| `401` | Authentication is enabled and the API key is missing or wrong |
| `403` | The backend ServiceAccount is not allowed to read the resource |
| `404` | The Pod, its namespace or the container does not exist |
| `410` | The pagination token expired, start again from the first page |
| `422` | Invalid parameters |
| `500` | Other Kubernetes API error, or an unexpected server error |
| `503` | Kubernetes configuration is missing, the cluster is unreachable, metrics-server is missing, the API server is throttling requests (with `Retry-After`), or it rejected the backend's credentials |
| `504` | The Kubernetes API did not answer within the timeout |

Errors are handled in one place: `app/core/errors.py`.

## Configuration

All settings come from environment variables with the `KUBEOPS_` prefix (`app/core/config.py`). Invalid values stop the app at startup.

| Variable | Default | Description |
|---|---|---|
| `KUBEOPS_LOG_LEVEL` | `INFO` | `DEBUG`, `INFO`, `WARNING` or `ERROR` |
| `KUBEOPS_LOG_FORMAT` | `json` | `json` (one JSON object per line, for Loki) or `text` (local development) |
| `KUBEOPS_KUBERNETES_CONNECT_TIMEOUT` | `5` | Seconds to connect to the API server |
| `KUBEOPS_KUBERNETES_READ_TIMEOUT` | `20` | Seconds to wait for a response |
| `KUBEOPS_KUBERNETES_RETRIES` | `1` | Retries for failed connections (0 to 5) |
| `KUBEOPS_READINESS_TIMEOUT` | `3` | Timeout of the `/ready` check |
| `KUBEOPS_AUTH_ENABLED` | `false` | Require an API key on `/api/v1/cluster/*` |
| `KUBEOPS_API_KEYS` | empty | Comma separated keys, at least 16 characters each |
| `KUBEOPS_CORS_ORIGINS` | empty | Comma separated browser origins, e.g. `https://dashboard.example` |
| `KUBEOPS_PROJECT_NAME`, `KUBEOPS_VERSION` | | Shown in the OpenAPI docs |

## Logging

Application logs are written to stdout as one JSON object per line, so Alloy and Loki can parse every field:

```json
{"timestamp": "2026-12-12T19:09:15.288+00:00", "level": "INFO", "logger": "app.access", "message": "GET /api/v1/cluster/namespaces 503", "method": "GET", "path": "/api/v1/cluster/namespaces", "status": 503, "duration_ms": 1165.7, "client": "10.244.0.1", "request_id": "demo-1"}
```

- **Request ID:** every request gets an ID, returned in the `X-Request-ID` response header. A client can send its own `X-Request-ID` (letters, digits, `.`, `_`, `-`, at most 128 characters) to follow one request across services. Every log line written while handling the request carries the same `request_id`, including errors and exceptions.
- **Access log:** one line per request with method, path, status and duration. `/health`, `/ready` and `/metrics` are logged at `DEBUG` only, so probes and Prometheus scrapes don't flood the logs. Uvicorn's own plain-text access log is turned off (`--no-access-log` in the Dockerfile and `compose.yaml`), so every request appears once, in JSON.
- **Errors:** exceptions include the stack trace in the `exception` field.

Example Loki queries:

```logql
{namespace="kubeops"} | json | request_id="demo-1"
{namespace="kubeops"} | json | logger="app.access" | status >= 500
{namespace="kubeops"} | json | logger="app.access" | duration_ms > 1000
```

Set `KUBEOPS_LOG_FORMAT=text` for readable logs during local development.

## Reliability

- The Kubernetes client is created once and shared, not on every request. If loading the config fails, the next request tries again.
- Every Kubernetes call has a connect and read timeout. Without it, a hanging API server would block the worker threads forever.
- `/health` only checks that the process is running, so a cluster outage does not make Kubernetes restart the backend. `/ready` checks the Kubernetes API, so a backend that can't reach the cluster is taken out of the Service.

## Security

### Authentication

Authentication is **off by default** so existing deployments keep working. For any shared or production environment:

1. Generate keys, e.g. `openssl rand -hex 32`.
2. Store them in a Kubernetes Secret and pass them as `KUBEOPS_API_KEYS`.
3. Set `KUBEOPS_AUTH_ENABLED=true`.

When enabled, every `/api/v1/cluster/*` endpoint requires the `X-API-Key` header. `/health`, `/ready` and `/metrics` stay open for probes and Prometheus. Keys are compared in constant time and never logged.

The backend logs a warning at startup while authentication is disabled.

### Required RBAC permissions

The backend runs as the `fastapi-sa` ServiceAccount with the read-only `fastapi-cluster-reader` ClusterRole (`security/rbac/`).

| Endpoint | API group | Resource | Verbs |
|---|---|---|---|
| Pods, Pod Details | `""` | `pods` | `get`, `list` |
| Pod Logs | `""` | `pods`, `pods/log` | `get` |
| Nodes | `""` | `nodes` | `list` |
| Services | `""` | `services` | `list` |
| Namespaces | `""` | `namespaces` | `list` |
| Events | `""` | `events` | `list` |
| Deployments | `apps` | `deployments` | `list` |
| Pod metrics | `metrics.k8s.io` | `pods` | `list` |
| Node metrics | `metrics.k8s.io` | `nodes` | `list`, plus core `nodes` `list` for allocatable |
| `/ready` | | `/version` (non-resource URL) | `get`, allowed for all authenticated users by default |

The backend never needs `create`, `update`, `patch`, `delete`, `secrets`, `pods/exec` or `pods/attach`.

### Secrets policy

Kubernetes Secret values must never be exposed through API responses.

- There is no Secrets endpoint, and the ServiceAccount cannot read Secrets.
- Responses contain only status and metadata. Environment variables, volume contents and container commands are never returned.
- Pod Logs return what the application wrote. Applications must not log secret values, and the logs endpoint should only be reachable with authentication enabled.

## Development

```bash
cd backend
pip install -r requirements-dev.txt   # app + test tools
uvicorn app.main:app --reload
python -m pytest tests/ -v
```

Tests mock the Kubernetes API, so they need no cluster and give the same result on every machine.

Integration tests that call a real backend in a real cluster (Kind in CI) live in `integration_tests/`. See [integration_tests/README.md](integration_tests/README.md).

### Coverage

Every test run also measures branch coverage of `app/` (settings in `pyproject.toml`) and prints the lines that are not covered. The run fails when total coverage drops below **95%**, so CI catches new code without tests. Current coverage is about 99%.

To run a single test file quickly without the coverage check:

```bash
python -m pytest tests/test_pods.py --no-cov
```

| Area | Tests |
|---|---|
| Endpoints | `test_pods.py`, `test_pod_details.py`, `test_pod_logs.py`, `test_nodes.py`, `test_services.py`, `test_deployments.py`, `test_namespaces.py`, `test_events.py` |
| Filters and pagination | `test_namespace_filter.py`, `test_pagination.py` |
| Errors, timeouts, client | `test_errors.py`, `test_reliability.py` |
| Health and readiness | `test_health.py`, `test_readiness.py` |
| Resource metrics | `test_metrics_api.py` |
| Security | `test_security.py` |
| Structured logging and request IDs | `test_request_logging.py` |
| OpenAPI completeness | `test_openapi.py` |
| Metrics | `test_metrics.py` |
| Edge cases (node status, missing fields, config source) | `test_edge_cases.py` |
