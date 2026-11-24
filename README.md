# KubeOps Platform

A collaborative Kubernetes Cluster Management and Monitoring Platform built with FastAPI, Kubernetes, Prometheus, Alertmanager, and Grafana.

## Project Overview

KubeOps is designed to provide Kubernetes resource visibility, infrastructure monitoring, and operational observability through a centralized platform.

The project combines a FastAPI backend with Kubernetes-native infrastructure components to collect metrics, monitor cluster health, detect operational issues, and visualize infrastructure performance.

### Core Features

- Kubernetes resource monitoring through a FastAPI backend.
- Kubernetes API integration with ServiceAccount authentication and RBAC.
- Prometheus-based infrastructure and Kubernetes metrics collection.
- Alert rules for node health and Kubernetes Pod container restarts.
- Alertmanager integration for alert grouping and severity-based routing.
- Grafana dashboards for infrastructure visualization.
- Containerized workloads and Kubernetes deployment manifests.
- Persistent storage for monitoring components.

## Architecture

```text
                    Kubernetes Cluster
                           |
             +-------------+-------------+
             |                           |
             v                           v
        FastAPI Backend             Monitoring Stack
             |                           |
             v                 +---------+----------+
       Kubernetes API          |                    |
             |                 v                    v
             |            Node Exporter      kube-state-metrics
             |                 |                    |
             |                 +---------+----------+
             |                           |
             |                           v
             |                       Prometheus
             |                           |
             |                    +------+------+
             |                    |             |
             |                    v             v
             |                Grafana      Alertmanager
             |                Dashboard   Alert Routing
             |
             v
       Kubernetes Resources
       Pods / Nodes / Services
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
| Host Metrics | Node Exporter |
| Kubernetes Metrics | kube-state-metrics |
| API Testing | pytest |
| Kubernetes Integration | Kubernetes Python Client |

## Development Branches

| Branch | Responsibility |
|---|---|
| `main` | Stable and integrated code |
| `devops` | Kubernetes, infrastructure, security, logging, Docker, CI/CD |
| `backend` | Python, FastAPI, API development, integration, testing |
| `feat/prometheus-alertmanager` | Prometheus alerting and Alertmanager integration |

## Backend

The FastAPI backend communicates with the Kubernetes API and provides read-only endpoints for retrieving cluster resources.

### API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| GET | `/health` | Backend health check |
| GET | `/api/v1/cluster/pods` | Retrieve Kubernetes Pods with readiness and restart counts |
| GET | `/api/v1/cluster/nodes` | Retrieve Kubernetes Nodes |
| GET | `/api/v1/cluster/services` | Retrieve Kubernetes Services |
| GET | `/docs` | Interactive Swagger API documentation |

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

### Backend Testing

Run automated tests using pytest:

```bash
python -m pytest -v
```

## Monitoring and Observability

The monitoring stack is deployed in the Kubernetes `monitoring` namespace.

### Monitoring Components

| Component | Version | Purpose |
|---|---|---|
| Prometheus | v3.5.0 | Metrics collection, storage, and alert evaluation |
| Alertmanager | v0.28.1 | Alert grouping and routing |
| Grafana | v12.2.0 | Metrics visualization and dashboards |
| Node Exporter | v1.9.1 | Host-level metrics collection |
| kube-state-metrics | v2.15.0 | Kubernetes object state metrics |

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

Grafana is provisioned with a Prometheus datasource and a dashboard named:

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

Grafana uses persistent storage through a 5 GiB PVC.

The Grafana Deployment expects a Kubernetes Secret named `grafana-admin` containing `admin-user` and `admin-password` keys. Credentials must be supplied securely and must never be committed to the repository.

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

## Security

Security controls implemented across the monitoring stack include:

- Kubernetes ServiceAccounts and RBAC.
- Least-privilege permissions for monitoring components.
- Non-root execution where configured.
- RuntimeDefault seccomp profiles where configured.
- Disabled privilege escalation where configured.
- Dropped Linux capabilities where configured.
- Read-only root filesystems for selected components.
- Persistent storage for monitoring data.
- Kubernetes Secrets for Grafana credentials.

Node Exporter requires host-level visibility to collect infrastructure metrics and therefore uses host networking and host PID access.

## Repository Structure

```text
kubeops-platform/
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
│       ├── grafana.yaml
│       └── grafana-dashboard.yaml
├── docker/
├── docs/
├── infrastructure/
├── logging/
├── scripts/
├── security/
└── README.md
```

## Project Progress

- [x] FastAPI backend setup.
- [x] Health check endpoint.
- [x] Kubernetes Pods API.
- [x] Kubernetes Nodes API.
- [x] Kubernetes Services API.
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

## Future Improvements

- [ ] Configure external Alertmanager notification receivers.
- [ ] Expand Kubernetes resource monitoring.
- [ ] Add additional Grafana dashboards.
- [ ] Expand infrastructure validation and automated testing.
- [ ] Implement additional backend resource endpoints.
- [ ] Improve operational documentation and runbooks.
