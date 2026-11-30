# KubeOps Platform

A collaborative Kubernetes Cluster Management and Monitoring Platform built with FastAPI, Kubernetes, Prometheus, Alertmanager, Grafana, and Loki.

## Project Overview

KubeOps is designed to provide Kubernetes resource visibility, infrastructure monitoring, centralized logging, and operational observability through a unified platform.

The project combines a FastAPI backend with Kubernetes-native infrastructure components to collect metrics, monitor cluster health, detect operational issues, centralize container logs, and visualize infrastructure performance.

### Core Features

- Kubernetes resource monitoring through a FastAPI backend.
- Kubernetes API integration with ServiceAccount authentication and RBAC.
- Prometheus-based infrastructure and Kubernetes metrics collection.
- Alert rules for node health and Kubernetes Pod container restarts.
- Alertmanager integration for alert grouping and severity-based routing.
- Grafana dashboards for infrastructure visualization.
- Centralized Kubernetes container log collection using Grafana Alloy.
- Log aggregation, storage, and querying through Grafana Loki.
- Grafana integration with Prometheus and Loki datasources.
- Containerized workloads and Kubernetes deployment manifests.
- Persistent storage for monitoring and logging components.
- Automated backend tests.
- Automated Kubernetes manifest validation.
- GitHub Actions CI pipeline for infrastructure validation.

## Architecture

```text
                         Kubernetes Cluster
                                |
                  +-------------+-------------+
                  |                           |
                  v                           v
             FastAPI Backend             Monitoring Stack
                  |                           |
                  v                  +--------+---------+
             Kubernetes API          |                  |
                  |                  v                  v
                  |             Node Exporter     kube-state-metrics
                  |                  |                  |
                  |                  +--------+---------+
                  |                           |
                  |                           v
                  |                       Prometheus
                  |                           |
                  |                    +------+------+
                  |                    |             |
                  |                    v             v
                  |                 Grafana      Alertmanager
                  |                 Dashboard   Alert Routing
                  |
                  |             Kubernetes Resources
                  |             Pods / Nodes / Services / Deployments
                  |
                  |             Container Logs
                  |                    |
                  |                    v
                  |                  Alloy
                  |                    |
                  |                    v
                  |                   Loki
                  |                    |
                  +--------------------+
                                       |
                                       v
                               Grafana Log Explorer
```

## Technology Stack

| Component | Technology |
|---|---|
| Backend | Python, FastAPI |
| Containerization | Docker |
| Orchestration | Kubernetes |
| Infrastructure Monitoring | Prometheus |
| Alert Management | Alertmanager |
| Visualization | Grafana |
| Centralized Logging | Grafana Loki |
| Log Collection | Grafana Alloy |
| Host Metrics | Node Exporter |
| Kubernetes Metrics | kube-state-metrics |
| API Testing | pytest |
| Infrastructure Testing | Python unittest |
| CI/CD | GitHub Actions |
| Kubernetes Integration | Kubernetes Python Client |
| Manifest Validation | Python, PyYAML |

## Development Branches

| Branch | Responsibility |
|---|---|
| `main` | Stable and integrated code |
| `devops` | Kubernetes, infrastructure, security, logging, Docker, CI/CD |
| `backend` | Python, FastAPI, API development, integration, testing |
| `feat/prometheus-alertmanager` | Prometheus alerting and Alertmanager integration |
| `feat/loki-centralized-logging` | Loki deployment, Alloy log collection, and Grafana logging integration |

## Backend

The FastAPI backend communicates with the Kubernetes API and provides read-only endpoints for retrieving cluster resources.

### API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| GET | `/health` | Backend health check |
| GET | `/api/v1/cluster/pods` | Retrieve Kubernetes Pods with readiness and restart counts |
| GET | `/api/v1/cluster/nodes` | Retrieve Kubernetes Nodes |
| GET | `/api/v1/cluster/services` | Retrieve Kubernetes Services |
| GET | `/api/v1/cluster/deployments` | Retrieve Kubernetes Deployments with replica counts and rollout status |
| GET | `/api/v1/cluster/namespaces` | Retrieve Kubernetes Namespaces with status and creation time |
| GET | `/api/v1/cluster/pods/{namespace}/{pod_name}` | Retrieve one Pod with conditions and per-container status |
| GET | `/api/v1/cluster/pods/{namespace}/{pod_name}/logs` | Retrieve the logs of one container in a Pod |
| GET | `/api/v1/cluster/events` | Retrieve Kubernetes Events, filtered by namespace and resource |
| GET | `/docs` | Interactive Swagger API documentation |

The Pods, Services and Deployments endpoints accept an optional `namespace` query parameter:

    curl "http://127.0.0.1:8000/api/v1/cluster/pods?namespace=kube-system"

Without it, they return resources from all namespaces. The value must be a valid Kubernetes namespace name (lowercase letters, numbers and `-`, at most 63 characters); otherwise the API returns `422`.

### Pod Details

`GET /api/v1/cluster/pods/{namespace}/{pod_name}` returns the Pod summary plus its conditions and the state of each container, including why the last run stopped:

```json
{
  "name": "web-7d9f",
  "namespace": "default",
  "status": "Running",
  "node": "worker-01",
  "pod_ip": "10.244.0.5",
  "ready_containers": 0,
  "total_containers": 1,
  "restart_count": 5,
  "start_time": "2026-11-01T12:00:00Z",
  "conditions": [
    {
      "type": "Ready",
      "status": "False",
      "reason": "ContainersNotReady",
      "message": "containers with unready status: [app]",
      "last_transition_time": "2026-11-01T12:05:00Z"
    }
  ],
  "containers": [
    {
      "name": "app",
      "image": "example/app:1.0",
      "ready": false,
      "restart_count": 5,
      "state": "waiting",
      "state_reason": "CrashLoopBackOff",
      "state_message": "back-off 5m0s restarting failed container",
      "last_termination_reason": "OOMKilled",
      "last_termination_exit_code": 137
    }
  ]
}
```

`state` is one of `running`, `waiting`, `terminated` or `unknown` (no status yet, e.g. the Pod is not scheduled).

### Pod Logs

`GET /api/v1/cluster/pods/{namespace}/{pod_name}/logs` returns the end of one container's log.

| Query parameter | Default | Description |
|---|---|---|
| `container` | only container | Container name. Required when the Pod has more than one container (`400` lists the names) |
| `tail_lines` | `100` | Number of lines from the end of the log (1 to 5000) |
| `previous` | `false` | Return the log of the previous container, e.g. the one that crashed before a restart |

    curl "http://127.0.0.1:8000/api/v1/cluster/pods/kubeops/web-7d9f/logs?tail_lines=50&previous=true"

```json
{
  "pod": "web-7d9f",
  "namespace": "kubeops",
  "container": "app",
  "previous": true,
  "tail_lines": 50,
  "logs": "Starting server...\nERROR: out of memory\n"
}
```

A response is capped at 1 MiB. Logs come straight from the kubelet, so they cover only the current and the previous container. For older or deleted Pods, use Loki in Grafana.

### Events

`GET /api/v1/cluster/events` returns Kubernetes Events, newest first.

| Query parameter | Description |
|---|---|
| `namespace` | Only events in this namespace |
| `kind` | Kind of the related resource, e.g. `Pod` or `Deployment` |
| `name` | Name of the related resource |
| `type` | `Normal` or `Warning` |
| `limit` | Maximum number of events (default `100`, at most `1000`) |

    curl "http://127.0.0.1:8000/api/v1/cluster/events?namespace=kubeops&kind=Pod&name=web-7d9f&type=Warning"

```json
[
  {
    "namespace": "kubeops",
    "type": "Warning",
    "reason": "BackOff",
    "message": "Back-off restarting failed container app in pod web-7d9f",
    "object_kind": "Pod",
    "object_name": "web-7d9f",
    "count": 12,
    "first_seen": "2026-11-01T12:01:00Z",
    "last_seen": "2026-11-01T12:20:00Z"
  }
]
```

### Error Responses

Kubernetes errors are handled in one place (`backend/app/core/errors.py`) and return the same responses on every endpoint:

| Status | When |
|---|---|
| `422` | Invalid request parameters, such as an invalid namespace or Pod name |
| `400` | Kubernetes rejected the request, e.g. no previous container to read logs from |
| `404` | The requested resource (for example a Pod, its namespace or a container) does not exist |
| `403` | The backend ServiceAccount is not allowed to read the resource |
| `503` | The Kubernetes configuration is missing or the cluster is unreachable |
| `500` | Any other Kubernetes API error |

### Kubernetes Integration

The backend supports two Kubernetes configuration modes:

- Local development using the local kubeconfig file.
- In-cluster authentication using Kubernetes ServiceAccount credentials.

Additional capabilities include:

- Kubernetes API error handling and logging.
- Separation of API routes, schemas, and services.
- RBAC enforcement.
- Restricted access to Kubernetes resources.
- Automated tests for API behavior and error handling.

The RBAC configuration follows the principle of least privilege. Unauthorized access to Kubernetes Secrets is denied.

### Required RBAC Permissions

The backend runs as the `fastapi-sa` ServiceAccount, bound to the read-only `fastapi-cluster-reader` ClusterRole (`security/rbac/`). Each endpoint needs:

| Endpoint | API group | Resource | Verbs |
|---|---|---|---|
| Pods, Pod Details | `""` (core) | `pods` | `get`, `list` |
| Pod Logs | `""` (core) | `pods`, `pods/log` | `get` |
| Nodes | `""` (core) | `nodes` | `list` |
| Services | `""` (core) | `services` | `list` |
| Namespaces | `""` (core) | `namespaces` | `list` |
| Events | `""` (core) | `events` | `list` |
| Deployments | `apps` | `deployments` | `list` |

The backend never needs `create`, `update`, `patch` or `delete`, and never needs `secrets`, `pods/exec` or `pods/attach`.

### Secrets Policy

Kubernetes Secret values must never be exposed through API responses.

- The backend has no endpoint for Secrets, and its ServiceAccount cannot read them.
- Response schemas contain only status and metadata fields. Environment variables, volume contents and container commands are not returned.
- Pod Logs return what the application wrote. Applications must not log secret values, and access to the logs endpoint should be limited to trusted users.

### Running the Backend

Navigate to the backend directory:

```bash
cd backend
```

Install dependencies:

```bash
pip install -r requirements.txt
```

Start the development server:

```bash
uvicorn app.main:app --reload
```

Available endpoints:

- Swagger UI: `http://127.0.0.1:8000/docs`
- Health check: `http://127.0.0.1:8000/health`

### Running with Podman Compose

KubeOps also supports running the backend locally using rootless Podman and Podman Compose.

The host Kubernetes kubeconfig is mounted read-only. Rootless Podman uses user-namespace mapping to provide secure access without changing host file permissions.

Build the backend image from the repository root:

    podman build -t localhost/kubeops-backend:slim-test -f backend/Dockerfile backend

Start the backend:

    podman-compose up -d

Verify the API:

    curl http://127.0.0.1:8000/health
    curl http://127.0.0.1:8000/api/v1/cluster/nodes
    curl http://127.0.0.1:8000/api/v1/cluster/pods
    curl http://127.0.0.1:8000/api/v1/cluster/services
    curl http://127.0.0.1:8000/api/v1/cluster/deployments

Stop the backend:

    podman-compose down

**Runtime considerations:**

- Requires Podman, Podman Compose, and a locally accessible Kubernetes cluster.
- The kubeconfig is mounted at `/run/kube/config` with read-only access.
- The container runs as UID/GID `10001:10001`.
- Rootless Podman uses `keep-id` user-namespace mapping.
- Host networking provides access to the local Kubernetes API server.
- The API listens on `127.0.0.1:8000` for local development.

### Backend Testing

Run automated tests using pytest:

```bash
python -m pytest -v
```

### Infrastructure Validation

KubeOps includes a Python-based Kubernetes manifest validator to perform structural checks on deployment and monitoring manifests.

Run the validator from the repository root:

```bash
python3 scripts/validate_manifests.py
```

The validator checks:

- YAML parsing and syntax.
- Required Kubernetes resource fields, including `apiVersion`, `kind`, and `metadata.name`.
- Duplicate resource definitions.
- Deployment, DaemonSet, and StatefulSet selector consistency with Pod template labels.

The validator currently scans:

- `deploy/kubernetes/`
- `deploy/monitoring/`

This is a custom structural validation tool. It does not replace full Kubernetes API schema validation.

### Manifest Validator Tests

Run the automated unit tests:

```bash
python3 -m unittest discover -s scripts/tests -v
```

The test suite covers:

- Valid Kubernetes manifests.
- Invalid YAML syntax.
- Duplicate resource definitions.
- Mismatched workload selectors.

Check Python syntax:

```bash
python3 -m py_compile scripts/validate_manifests.py scripts/tests/test_validate_manifests.py
```

### Continuous Integration

KubeOps uses GitHub Actions to automatically execute infrastructure validation checks.

The workflow is defined in:

`.github/workflows/validation.yml`

The pipeline runs on:

- Pushes to `main` and `devops`.
- Pull requests targeting `main` and `devops`.
- Manual workflow dispatch.

The workflow performs:

1. Repository checkout.
2. Python 3.12 environment setup.
3. PyYAML dependency installation.
4. Kubernetes manifest validation.
5. Manifest validator unit tests.
6. Python syntax checks.

This provides automated validation before infrastructure changes are integrated into the project.

## Monitoring and Observability

The monitoring stack is deployed in the Kubernetes `monitoring` namespace.

### Monitoring Components

| Component | Version | Purpose |
|---|---|---|
| Prometheus | v3.5.0 | Metrics collection, storage, and alert evaluation |
| Alertmanager | v0.28.1 | Alert grouping and routing |
| Grafana | v12.2.0 | Metrics visualization and log exploration |
| Node Exporter | v1.9.1 | Host-level metrics collection |
| kube-state-metrics | v2.15.0 | Kubernetes object state metrics |
| Alloy | v1.8.3 | Kubernetes container log collection and forwarding |
| Loki | v3.5.0 | Centralized log storage and querying |

### Prometheus

Prometheus collects infrastructure and Kubernetes metrics.

Configuration includes:

- 15-second scrape interval.
- 15-second rule evaluation interval.
- Seven-day TSDB retention.
- Kubernetes Pod discovery using Prometheus scrape annotations.
- Kubernetes Node discovery through the Kubernetes API proxy.
- Persistent storage using a 5 GiB PVC.

Prometheus configuration:

`deploy/monitoring/prometheus.yaml`

### Metrics Collection

**Node Exporter**

Node Exporter runs as a Kubernetes DaemonSet and collects host-level metrics, including:

- CPU utilization.
- Memory utilization.
- Filesystem usage.
- Network traffic.
- System uptime.

**kube-state-metrics**

kube-state-metrics exposes Kubernetes object state metrics, including:

- Pod information.
- Container status.
- Container restart counters.
- Namespace information.

Its ServiceAccount uses restricted read-only permissions to list and watch Pods and Namespaces.

### Prometheus Alert Rules

Alert rules are defined in:

`deploy/monitoring/prometheus-alert-rules.yaml`

| Alert | Condition | Severity | Pending Duration |
|---|---|---|---|
| `HighNodeCPU` | CPU utilization above 80% | warning | 5 minutes |
| `HighNodeMemory` | Memory utilization above 85% | warning | 5 minutes |
| `LowNodeDiskSpace` | Root filesystem available space below 15% | critical | 5 minutes |
| `MonitoringTargetDown` | Monitoring target unavailable (`up == 0`) | warning | 2 minutes |
| `KubernetesPodContainerRestarts` | Container restart detected within the last 10 minutes | warning | 1 minute |

The rules cover both infrastructure health and Kubernetes workload conditions.

### Alertmanager

Alertmanager receives alerts from Prometheus and handles alert grouping and routing.

Configuration:

`deploy/monitoring/alertmanager.yaml`

Current configuration:

- Groups alerts by `alertname`, `namespace`, and `instance`.
- Default group wait: 30 seconds.
- Group interval: 5 minutes.
- Default repeat interval: 4 hours.
- Critical alert group wait: 10 seconds.
- Critical alert repeat interval: 1 hour.

The current configuration uses an empty `default-receiver`.

Prometheus-to-Alertmanager alert delivery, active alert ingestion, configuration validation, and severity-based route matching have been verified.

External notification delivery through email, Telegram, or webhooks is not currently configured.

Alertmanager uses persistent storage through a 1 GiB PVC.

### Grafana

Grafana provides a unified interface for infrastructure metrics and centralized Kubernetes logs.

The deployment includes:

- Prometheus datasource provisioning.
- Loki datasource provisioning.
- KubeOps node monitoring dashboard.
- Persistent storage through a 5 GiB PVC.
- Kubernetes Secret-based administrator credentials.

The Grafana Deployment expects a Kubernetes Secret named `grafana-admin` containing `admin-user` and `admin-password` keys. Credentials must be supplied securely and must never be committed to the repository.

**Provisioned datasources**

| Datasource | Type | Internal Service URL |
|---|---|---|
| Prometheus | Prometheus | `http://prometheus.monitoring.svc.cluster.local:9090` |
| Loki | Loki | `http://loki.monitoring.svc.cluster.local:3100` |

Datasource configuration is maintained in the `grafana-datasources` ConfigMap in:

`deploy/monitoring/grafana.yaml`

**KubeOps - Node Overview**

The dashboard includes seven monitoring panels:

1. CPU Utilization
2. Memory Utilization
3. Root Disk Utilization
4. Network Receive (MB/s)
5. Network Transmit (MB/s)
6. Node Uptime
7. CPU Utilization per Core

The dashboard refresh interval is 30 seconds.

### Centralized Logging with Loki and Alloy

KubeOps uses Grafana Alloy and Grafana Loki to implement centralized Kubernetes container logging.

The logging pipeline is:

```text
Kubernetes Containers
        |
        v
/var/log/containers/*.log
        |
        v
Grafana Alloy
        |
        | CRI log parsing
        v
Loki Write API
        |
        v
Grafana Loki
        |
        v
Grafana Explore
```

**Grafana Alloy**

Alloy runs as a DaemonSet in the `monitoring` namespace.

Its responsibilities include:

- Reading container log files from `/var/log/containers`.
- Collecting logs from Kubernetes workloads on the node.
- Parsing CRI-formatted log entries.
- Forwarding log streams to Loki through its Kubernetes Service.
- Maintaining Alloy state using a host-mounted directory.

Configuration:

`deploy/monitoring/alloy.yaml`

The Alloy configuration uses static file matching rather than Kubernetes API discovery.

Security configuration includes:

- Disabled privilege escalation.
- Dropped Linux capabilities.
- Read-only root filesystem.
- Read-only mounts for container log directories.
- Dedicated ServiceAccount with automatic token mounting disabled.

Alloy runs as root because access to the host container log files requires the corresponding filesystem permissions.

**Grafana Loki**

Loki provides centralized log aggregation and querying.

Configuration:

`deploy/monitoring/loki.yaml`

Deployment characteristics:

- Loki version: `3.5.0`.
- Single-replica Kubernetes Deployment.
- HTTP service on port `3100`.
- ClusterIP Service.
- Filesystem-based log storage.
- TSDB index with schema version `v13`.
- Persistent storage using a 2 GiB PVC.
- Configured log retention period of 72 hours.
- Retention management through the Loki compactor.

Loki runs as a non-root user with dropped Linux capabilities and a RuntimeDefault seccomp profile.

The 72-hour retention setting defines the configured retention period. Actual storage capacity remains dependent on log volume and the available 2 GiB persistent volume.

**Log Exploration with Grafana**

To explore logs:

1. Open Grafana.
2. Navigate to Explore.
3. Select the Loki datasource.
4. Enter a LogQL query.

Example query for Kubernetes container logs:

```logql
{job="kubernetes"}
```

Additional filtering can be performed using available labels such as:

- `filename`
- `stream`
- `service_name`

The logging pipeline has been validated by querying Loki and retrieving actual Kubernetes container log streams through its API. Grafana's Loki datasource connection and log exploration have also been verified.

## Monitoring Deployment

Monitoring manifests are maintained in:

`deploy/monitoring/`

Create the monitoring namespace:

```bash
kubectl apply -f deploy/monitoring/namespace.yaml
```

Apply the monitoring resources:

```bash
kubectl apply -f deploy/monitoring/
```

Check deployed resources:

```bash
kubectl get pods,svc,pvc -n monitoring
```

Check Deployments:

```bash
kubectl get deployments -n monitoring
```

Check DaemonSets:

```bash
kubectl get daemonsets -n monitoring
```

### Accessing Monitoring Interfaces

The monitoring Services use ClusterIP. Access them locally through Kubernetes port forwarding.

**Prometheus**

```bash
kubectl port-forward -n monitoring svc/prometheus 9090:9090
```

Open:

`http://localhost:9090`

**Alertmanager**

```bash
kubectl port-forward -n monitoring svc/alertmanager 9093:9093
```

Open:

`http://localhost:9093`

**Grafana**

```bash
kubectl port-forward -n monitoring svc/grafana 3000:3000
```

Open:

`http://localhost:3000`

**Loki**

```bash
kubectl port-forward -n monitoring svc/loki 3100:3100
```

Check readiness:

`http://localhost:3100/ready`

## Monitoring Validation

Validate Prometheus alert rules:

```bash
kubectl exec -n monitoring deployment/prometheus -- \
  promtool check rules /etc/prometheus/rules/node-alerts.yml
```

Validate Alertmanager configuration:

```bash
kubectl exec -n monitoring deployment/alertmanager -- \
  amtool check-config /etc/alertmanager/alertmanager.yml
```

Inspect Prometheus alerts:

```bash
kubectl exec -n monitoring deployment/prometheus -- \
  wget -qO- http://localhost:9090/api/v1/alerts
```

Inspect alerts received by Alertmanager:

```bash
kubectl exec -n monitoring deployment/alertmanager -- \
  wget -qO- http://localhost:9093/api/v2/alerts
```

Inspect Alertmanager routing:

```bash
kubectl exec -n monitoring deployment/alertmanager -- \
  amtool config routes show \
  --config.file=/etc/alertmanager/alertmanager.yml
```

Check Loki readiness:

```bash
kubectl exec -n monitoring deployment/loki -- \
  wget -qO- http://localhost:3100/ready
```

Inspect available Loki labels:

```bash
kubectl port-forward -n monitoring svc/loki 3100:3100
```

In another terminal:

```bash
curl -s http://localhost:3100/loki/api/v1/labels
```

Query recent Kubernetes logs:

```bash
curl -G -s "http://localhost:3100/loki/api/v1/query_range" \
  --data-urlencode 'query={job="kubernetes"}' \
  --data-urlencode 'limit=5'
```

Check Alloy DaemonSet status:

```bash
kubectl get daemonset alloy -n monitoring
```

Inspect Alloy logs:

```bash
kubectl logs -n monitoring daemonset/alloy --tail=50
```

## Security

Security controls implemented across the platform include:

- Kubernetes ServiceAccounts and RBAC.
- Least-privilege permissions for monitoring components.
- Non-root execution where configured.
- RuntimeDefault seccomp profiles where configured.
- Disabled privilege escalation where configured.
- Dropped Linux capabilities where configured.
- Read-only root filesystems for selected components.
- Read-only mounts for host log directories where applicable.
- Persistent storage for monitoring and logging data.
- Kubernetes Secrets for Grafana credentials.
- Disabled automatic ServiceAccount token mounting for Alloy.

Node Exporter requires host-level visibility to collect infrastructure metrics and therefore uses host networking and host PID access.

Alloy requires host log access to collect container logs and runs with the filesystem permissions needed for that purpose.

## Repository Structure

```text
kubeops-platform/
├── .github/
│   └── workflows/
│       └── validation.yml
├── backend/
│   ├── app/
│   ├── tests/
│   └── requirements.txt
├── deploy/
│   ├── kubernetes/
│   └── monitoring/
│       ├── namespace.yaml
│       ├── prometheus.yaml
│       ├── prometheus-alert-rules.yaml
│       ├── alertmanager.yaml
│       ├── node-exporter.yaml
│       ├── kube-state-metrics.yaml
│       ├── alloy.yaml
│       ├── loki.yaml
│       ├── grafana.yaml
│       └── grafana-dashboard.yaml
├── docker/
├── docs/
├── infrastructure/
├── logging/
├── scripts/
│   ├── validate_manifests.py
│   └── tests/
│       └── test_validate_manifests.py
├── security/
└── README.md
```

## Project Progress

- [x] FastAPI backend setup.
- [x] Health check endpoint.
- [x] Kubernetes Pods API.
- [x] Kubernetes Nodes API.
- [x] Kubernetes Services API.
- [x] Kubernetes Deployments API with rollout status.
- [x] Namespace filtering for Pods, Services and Deployments.
- [x] Centralized Kubernetes error handling.
- [x] Kubernetes Namespaces API.
- [x] Pod Details API with conditions and container states.
- [x] Pod Logs API.
- [x] Kubernetes Events API with namespace and resource filters.
- [x] Kubernetes Python client integration.
- [x] Local and in-cluster Kubernetes configuration.
- [x] Backend automated tests.
- [x] Kubernetes RBAC integration.
- [x] Prometheus deployment and persistent storage.
- [x] Node Exporter deployment.
- [x] Grafana deployment and Prometheus datasource.
- [x] Provisioned KubeOps node dashboard.
- [x] kube-state-metrics integration.
- [x] Prometheus infrastructure alert rules.
- [x] Kubernetes Pod container restart alerting.
- [x] Alertmanager deployment and persistent storage.
- [x] Alert grouping and severity-based routing.
- [x] Prometheus-to-Alertmanager integration verification.
- [x] Loki deployment with persistent storage.
- [x] Grafana Alloy DaemonSet for Kubernetes container log collection.
- [x] CRI log parsing and forwarding to Loki.
- [x] Grafana Loki datasource provisioning.
- [x] Centralized log exploration through Grafana.
- [x] Kubernetes manifest validation script.
- [x] Automated manifest validator unit tests.
- [x] GitHub Actions validation workflow.
- [x] Infrastructure validation documentation.

## Future Improvements

- [ ] Configure external Alertmanager notification receivers.
- [ ] Expand Kubernetes resource monitoring.
- [ ] Add additional Grafana dashboards.
- [ ] Expand automated infrastructure test coverage.
- [ ] Implement additional backend resource endpoints.
- [ ] Improve operational documentation and runbooks.

## GitOps Deployment with Argo CD

- Argo CD version: v3.6.3
- Git repository: Zhenyaof/kubeops-platform
- Application: kubeops-app
- Manifest path: deploy/kubernetes
- Target branch: main
- Sync policy: Manual
- Deployment status: Synced
- Health status: Healthy

### Application Verification

The following endpoints were successfully tested through the Nginx LoadBalancer (192.168.166.10):

| Endpoint | Result |
|---|---|
| /health | HTTP 200 |
| /docs | HTTP 200 |
| /openapi.json | HTTP 200 |
| /api/v1/pods | HTTP 200 |
| /api/v1/nodes | HTTP 200 |

Nginx successfully forwards requests to the FastAPI backend, which communicates with the Kubernetes API.
