# KubeOps Platform

**A Kubernetes cluster management, observability, reliability, and security platform built with FastAPI, Kubernetes, Prometheus, Grafana, Loki, and Argo CD.**

KubeOps provides Kubernetes resource visibility, operational diagnostics, centralized monitoring and logging, workload autoscaling, API security, and GitOps-based deployment management. The project combines backend engineering and DevOps practices to build a maintainable Kubernetes operations platform.

---

## Architecture

```mermaid
flowchart TD
    Git[GitHub Repository] --> Argo[Argo CD]
    Argo --> K8s[Kubernetes Cluster]
    K8s --> API[FastAPI Backend]
    API --> KAPI[Kubernetes API]
    K8s --> Prom[Prometheus]
    K8s --> KSM[kube-state-metrics]
    K8s --> Node[Node Exporter]
    K8s --> Blackbox[Blackbox Exporter]
    K8s --> Alloy[Grafana Alloy]
    Alloy --> Loki[Loki]
    KSM --> Prom
    Node --> Prom
    Blackbox --> Prom
    Prom --> Grafana[Grafana]
    Loki --> Grafana
    Prom --> Alert[Alertmanager]
    HPA[Horizontal Pod Autoscaler] --> API
```

## Key Features

### Kubernetes Management Backend

The FastAPI backend provides read-only operational access to Kubernetes resources:

- Pod, Node, Service, Deployment, and Namespace visibility.
- Pod details, container status, restart counts, and diagnostics.
- Container log retrieval and Kubernetes Events.
- Dedicated ServiceAccount and least-privilege RBAC.
- Shared Kubernetes API client with configurable timeouts and retries.
- Consistent JSON error responses.

### Backend Reliability and API Design

- Configurable Kubernetes API connection and read timeouts.
- Shared Kubernetes API client initialization.
- Retry handling for failed connection attempts.
- Separate liveness (`/health`) and readiness (`/ready`) endpoints.
- Readiness checks Kubernetes API connectivity; liveness does not depend on it.
- HTTP 504 for API timeouts and HTTP 503 for unavailable cluster connections.
- Shared OpenAPI error schemas, descriptions, and examples.
- Pagination for Pods, Services, Deployments, Nodes, and Namespaces.
- Continuation tokens returned in the `X-Continue-Token` response header.
- Expired Kubernetes continuation tokens handled with HTTP 410.

### API Security

- Optional `X-API-Key` authentication for `/api/v1/cluster/*` endpoints.
- Constant-time API-key comparison.
- API key length validation and configurable multiple keys.
- Configuration through `KUBEOPS_*` environment variables.
- Kubernetes Secret-based API-key injection.
- Configurable CORS origins, with GET-only browser access.
- `/health`, `/ready`, and `/metrics` remain public for probes and monitoring.

See [backend/README.md](backend/README.md) for endpoint details, configuration, pagination, authentication, and RBAC requirements.

## Monitoring and Observability

The monitoring stack is maintained under `deploy/monitoring`.

| Component | Purpose |
|---|---|
| Prometheus | Metrics collection and querying |
| Alertmanager | Alert management |
| Grafana | Dashboards and visualization |
| kube-state-metrics | Kubernetes object-state metrics |
| Node Exporter | Node-level metrics |
| Blackbox Exporter | Synthetic HTTP availability monitoring |
| Grafana Alloy | Container log collection and forwarding |
| Loki | Centralized log aggregation |

### FastAPI Metrics

The backend exposes `/metrics` using `prometheus-fastapi-instrumentator`. Prometheus collects HTTP request metrics and Python process metrics. A Kubernetes pod scrape discovers the backend metrics endpoint.

### Synthetic Availability Monitoring

Blackbox Exporter probes the backend `/health` endpoint. Prometheus records `probe_success` to track application availability independently of application metrics.

### Grafana Dashboards

The platform includes dashboards for:

- Kubernetes node health and resource utilization.
- Backend autoscaling.
- API reliability and Service Level Objectives.

### Centralized Logging

Grafana Alloy collects container logs and forwards them to Loki. LogQL queries are available through Grafana for application and infrastructure troubleshooting.

### Alerting

Prometheus rule files contain 26 rules:

| Rule group | Rules |
|---|---:|
| Autoscaling | 5 |
| Node health | 5 |
| Service Level Objectives | 16 |
| **Total** | **26** |

Prometheus rules are validated with `promtool`.

## Kubernetes Autoscaling

The FastAPI backend uses Kubernetes Horizontal Pod Autoscaler (`autoscaling/v2`).

### HPA Configuration

| Parameter | Configuration |
|---|---|
| Workload | `kubeops-backend` |
| Namespace | `kubeops` |
| Minimum replicas | 1 |
| Maximum replicas | 3 |
| Scaling metric | CPU utilization |
| CPU utilization target | 70% |
| Scale-up policy | 1 Pod per 30 seconds |
| Scale-down stabilization | 300 seconds |
| Scale-down policy | 1 Pod per 60 seconds |

### Autoscaling Observability

Prometheus monitors HPA conditions, replica availability, desired versus available replicas, maximum replica utilization, and missing HPA metrics. A dedicated Grafana dashboard visualizes CPU utilization, replicas, HPA conditions, and scaling capacity.

### HPA Integration Testing

The repository includes an automated live integration test:

```bash
./scripts/test_hpa_autoscaling.sh --dry-run
./scripts/test_hpa_autoscaling.sh --run
```

The live test generates bounded CPU load, observes scale-up, removes the load, and verifies automatic scale-down. A previously verified scaling progression was `1 → 2 → 3 → 2 → 1`.

## Metrics Server

Metrics Server provides resource utilization metrics required by Kubernetes autoscaling. The deployment includes Metrics Server v0.9.1, Kubernetes Metrics API integration, and kubelet serving-certificate validation using a trusted Kubernetes CA.

Useful commands:

```bash
kubectl get apiservice v1beta1.metrics.k8s.io
kubectl top nodes
kubectl top pods -A
```

## Security Hardening

### RBAC Least Privilege

The backend uses the `fastapi-sa` ServiceAccount and the `fastapi-cluster-reader` ClusterRole:

- `get` and `list` on Pods, Services, Namespaces, Nodes, Events, and Deployments.
- `get` on Pod logs.
- No Secrets API access.
- No Kubernetes write permissions.
- Unused `watch` permissions removed.

The ClusterRoleBinding provides cluster-wide read visibility for the dashboard. This is intentional for the current platform design and remains a security consideration.

RBAC manifests are maintained under `security/rbac/`.

### Pod Security Admission

The `kubeops` namespace uses Kubernetes Pod Security Standards in **Audit** and **Warn** modes with policy version `v1.37` and the `restricted` profile. Enforcement is not enabled. The policy is scoped to `kubeops`; it does not change `monitoring` or `redis-lab`.

### Container Security

The backend container is configured with:

- Non-root UID/GID `10001`.
- Privilege escalation disabled.
- All Linux capabilities dropped.
- Read-only root filesystem.
- `RuntimeDefault` seccomp profile.
- CPU and memory requests and limits.
- Dedicated writable `/tmp` volume.

### API Authentication and Secrets

When enabled, cluster API endpoints require the `X-API-Key` header. The Kubernetes deployment enables authentication with `KUBEOPS_AUTH_ENABLED=true` and obtains `KUBEOPS_API_KEYS` from the Kubernetes Secret `kubeops-api-keys`. API key values must not be committed to Git.

### Dependency and Image Scanning

GitHub Actions runs:

- `pip-audit` against the pinned Python dependencies in `backend/requirements.txt`.
- Trivy against the locally built backend container image.

The Trivy job fails on fixable HIGH and CRITICAL OS/library vulnerabilities. Pull requests are scanned without publishing images; pushes to `main` publish to GHCR only after the security checks succeed.

See [docs/security-hardening.md](docs/security-hardening.md) for the controls and follow-up items.

## Backend API

Local development URL: `http://127.0.0.1:8000`

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/health` | Liveness check |
| GET | `/ready` | Readiness check against Kubernetes API |
| GET | `/metrics` | Prometheus metrics |
| GET | `/api/v1/cluster/pods` | List Pods |
| GET | `/api/v1/cluster/pods/{namespace}/{pod_name}` | Pod details |
| GET | `/api/v1/cluster/pods/{namespace}/{pod_name}/logs` | Container logs |
| GET | `/api/v1/cluster/nodes` | List Nodes |
| GET | `/api/v1/cluster/services` | List Services |
| GET | `/api/v1/cluster/deployments` | List Deployments |
| GET | `/api/v1/cluster/namespaces` | List Namespaces |
| GET | `/api/v1/cluster/events` | List Events |
| GET | `/docs` | Swagger API documentation |

Cluster endpoints require an API key when authentication is enabled:

```http
X-API-Key: <your-api-key>
```

For detailed parameters, response schemas, configuration, and authentication instructions, see [backend/README.md](backend/README.md).

## CI/CD and GitOps

### GitHub Actions

The repository includes three main workflows:

| Workflow | Responsibility |
|---|---|
| `backend-ci.yml` | Backend tests and Docker image build |
| `validation.yml` | Kubernetes manifests, autoscaling, and monitoring validation |
| `publish-image.yml` | Dependency auditing, Trivy image scanning, and GHCR publishing |

The workflows cover backend tests with pytest, Kubernetes manifest validation, autoscaling validation, Prometheus rule validation, Python dependency auditing, container vulnerability scanning, and backend image publishing.

### GitHub Container Registry

Backend images are published to:

```text
ghcr.io/zhenyaof/kubeops-backend
```

The publishing workflow supports commit-SHA and `latest` tags.

### Argo CD

KubeOps uses separate Argo CD Applications:

| Application | Source path |
|---|---|
| `kubeops-app` | `deploy/kubernetes` |
| `monitoring-app` | `deploy/monitoring` |

Both applications are managed through GitOps. Synchronization safety options include `Prune=false` and `Delete=false`.

Application manifests are maintained under `infrastructure/argocd/`.

## Testing and Validation

### Backend Tests

```bash
cd backend
pip install -r requirements.txt
python -m pytest tests/ -v
```

Backend tests cover Kubernetes API reliability and timeouts, readiness and health checks, OpenAPI completeness, pagination, API-key authentication, CORS behavior, and configuration validation.

### Kubernetes Manifest Validation

From the repository root:

```bash
python3 scripts/validate_manifests.py
```

### Autoscaling Configuration Validation

```bash
python3 scripts/validate_autoscaling.py
```

### GitOps Runtime Validation

```bash
python3 scripts/validate_gitops_state.py
```

### Prometheus Rule Validation

```bash
python3 scripts/validate_prometheus_rules.py --mode cluster
```

### HPA Test Harness

```bash
python3 -m unittest discover \
  -s scripts/tests \
  -p 'test_hpa_autoscaling.py' -v
```

The live HPA integration test requires access to the Kubernetes lab cluster and is not run on standard GitHub-hosted runners.

## Documentation

| Document | Description |
|---|---|
| [backend/README.md](backend/README.md) | API endpoints, configuration, pagination, authentication, and RBAC |
| [docs/kubernetes-reliability.md](docs/kubernetes-reliability.md) | Monitoring, SLOs, alerting, and reliability |
| [docs/stage-1-integration-e2e.md](docs/stage-1-integration-e2e.md) | Integration and E2E results |
| [docs/security-hardening.md](docs/security-hardening.md) | Security architecture and hardening controls |
| [docs/local-image-gitops-deployment.md](docs/local-image-gitops-deployment.md) | Local image deployment through GitOps |
| [docs/argocd-hpa-gitops-recovery.md](docs/argocd-hpa-gitops-recovery.md) | Argo CD and HPA recovery procedures |

## Project Structure

```text
kubeops-platform/
├── backend/
│   ├── app/
│   │   ├── api/
│   │   ├── core/
│   │   ├── schemas/
│   │   └── services/
│   ├── tests/
│   ├── Dockerfile
│   └── requirements.txt
├── deploy/
│   ├── kubernetes/
│   └── monitoring/
├── infrastructure/
│   └── argocd/
├── security/
│   └── rbac/
├── scripts/
│   ├── tests/
│   └── validation and integration scripts
├── docs/
└── .github/
    └── workflows/
```

## Project Roadmap

### Stage 1 — Integration and E2E Testing

- [x] FastAPI and Kubernetes integration.
- [x] Prometheus metrics and Blackbox health probes.
- [x] Grafana dashboards and centralized logging.
- [x] HPA integration and autoscaling observability.
- [x] Monitoring GitOps adoption.
- [x] Integration and E2E documentation.

### Stage 2 — Security Hardening

- [x] RBAC least privilege.
- [x] Pod Security Admission Audit and Warn policies.
- [x] Non-root and restricted backend container.
- [x] API-key authentication and Kubernetes Secret integration.
- [x] Readiness and liveness separation.
- [x] Python dependency vulnerability auditing.
- [x] Container image vulnerability scanning.
- [x] Security documentation.

### Stage 3 — Backup and Disaster Recovery

- [ ] Kubernetes configuration and manifest backup.
- [ ] Persistent monitoring data backup.
- [ ] Backup scheduling and retention.
- [ ] Restore procedures.
- [ ] Disaster recovery testing.

### Stage 4 — Final Release

- [ ] Final platform-wide validation.
- [ ] Operational and deployment documentation.
- [ ] Architecture and workflow review.
- [ ] Project demonstration and release preparation.

---

**KubeOps Platform** — Kubernetes visibility, observability, reliability, security, and operational management.
