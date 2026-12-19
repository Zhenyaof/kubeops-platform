# KubeOps Platform

**A Kubernetes cluster management, observability, reliability, security, and disaster recovery platform built with FastAPI, Kubernetes, Prometheus, Grafana, Loki, and Argo CD.**

KubeOps combines backend engineering and DevOps practices to provide Kubernetes resource visibility, operational diagnostics, centralized monitoring and logging, workload autoscaling, API security, GitOps-based deployment management, and automated backup and recovery workflows.

> **Project status:** KubeOps Platform **v1.0.0** is released. The platform brings together Kubernetes management, FastAPI, GitOps, observability, autoscaling, security hardening, and monitoring disaster recovery. The latest retained monitoring snapshot `kubeops-monitoring-20261215T230119Z` is 55 MB, and all 17 entries in its SHA-256 manifest passed verification. A separate manual backup-and-replication run on December 15, 2026, transferred a 32 MB snapshot to a secondary VMware VM and passed remote SHA-256 verification for all 16 manifest entries. The daily systemd timer is enabled and active; a timer-triggered cycle has not yet been independently verified. A fresh isolated restore drill completed successfully: the Kubernetes Job reached `Complete` (`1/1`) in 17 seconds and validated all four monitoring data sets. The secondary VM shares the physical host, so independent physical-host or cloud backup remains future work.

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
    API --> Prom

    Prom --> Grafana[Grafana]
    Loki --> Grafana
    Prom --> Alert[Alertmanager]

    HPA[Horizontal Pod Autoscaler] --> API

    Backup[Monitoring Backup Automation] --> PVC[Monitoring PVCs]
    PVC --> Restore[Isolated Restore Drill]
    Backup --> Replication[SSH / rsync Replication]
    Replication --> Secondary[Secondary VMware VM]
```

## Key Features

### 1. Kubernetes Management Backend

The FastAPI backend provides read-only operational access to Kubernetes resources:

- Pod, Node, Service, Deployment, and Namespace visibility.
- Pod details, container status, restart counts, and diagnostics.
- Container log retrieval and Kubernetes Events.
- Pod and Node CPU/memory metrics from the Kubernetes Metrics API, including Node usage percentages against allocatable capacity.
- Dedicated Kubernetes ServiceAccount.
- Least-privilege RBAC configuration.
- Shared Kubernetes API client with configurable timeouts and retries.
- Consistent JSON error responses.

### 2. Backend Reliability and API Design

- Shared Kubernetes API client initialization and connection handling.
- Configurable Kubernetes API connection and read timeouts.
- Retry handling for failed connection attempts.
- Separate liveness (`/health`) and readiness (`/ready`) endpoints.
- Readiness checks Kubernetes API connectivity.
- HTTP 504 for API timeouts and HTTP 503 for unavailable cluster connections.
- Shared OpenAPI error schemas, descriptions, and examples.
- Pagination for Pods, Services, Deployments, Nodes, and Namespaces.
- Continuation tokens returned in the `X-Continue-Token` response header.
- Expired Kubernetes continuation tokens handled with HTTP 410.

Additional Kubernetes API and response-handling safeguards:

- Kubernetes API throttling (`429`) is translated into HTTP `503`, with the `Retry-After` header preserved when valid and a one-second fallback otherwise.
- Rejected Kubernetes API credentials (`401`) return a clear HTTP `503` response indicating that the backend could not authenticate to the cluster.
- Missing Node information, including unavailable kubelet metadata, is handled without breaking the Nodes endpoint.
- Pod and Node metrics parsing handles missing metadata, null usage values, and incomplete Node status or allocatable capacity.
- Missing CPU and memory quantities default safely to zero; utilization percentages remain `null` when capacity is unavailable.

### 3. API Security

- Optional `X-API-Key` authentication for cluster API endpoints.
- Constant-time API-key comparison.
- API key length validation and configurable multiple keys.
- Configuration through `KUBEOPS_*` environment variables.
- Kubernetes Secret-based API-key injection.
- Configurable CORS origins.
- GET-only browser access.
- Public health, readiness, and metrics endpoints for monitoring.

See [backend/README.md](backend/README.md) for API details, configuration, authentication, pagination, and RBAC requirements.

![FastAPI Swagger UI showing the KubeOps backend API documentation](docs/screenshots/01-fastapi-swagger.png)

*FastAPI OpenAPI documentation and available Kubernetes operations.*

---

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

The main telemetry paths are:

```mermaid
flowchart LR
    Workloads[Kubernetes Workloads] --> Alloy[Grafana Alloy]
    Alloy --> Loki[Loki]
    Loki --> Explore[Grafana Explore]
    API[FastAPI Backend] --> Metrics[/metrics/]
    Metrics --> Prom[Prometheus]
    Prom --> Dashboards[Grafana Dashboards]
    Prom --> Alertmanager[Alertmanager]
```


### FastAPI Metrics

The backend exposes `/metrics` using `prometheus-fastapi-instrumentator`.

Prometheus collects HTTP request metrics and Python process metrics. A Kubernetes pod scrape discovers the backend metrics endpoint.

### Synthetic Availability Monitoring

Blackbox Exporter probes the backend `/health` endpoint.

Prometheus records `probe_success` to track application availability independently of application metrics.

The Prometheus Targets view provides a runtime check of discovered scrape targets and their health:

![Prometheus targets showing KubeOps and Kubernetes scrape targets](docs/screenshots/03-prometheus-targets.png)

*Prometheus target health for the KubeOps monitoring environment.*

### Grafana Dashboards

The platform includes dashboards for:

- Kubernetes node health and resource utilization.
- Backend autoscaling.
- API reliability and Service Level Objectives.

![Grafana node overview dashboard showing CPU, memory, disk, network, and uptime metrics](docs/screenshots/02-grafana-node-overview.png)

*Grafana node overview dashboard.*

### Centralized Logging

Grafana Alloy collects container logs and forwards them to Loki.

Application logs are emitted to stdout as one structured JSON object per line. Each request has an `X-Request-ID`, which is returned in the HTTP response and included in request-scoped log records, including exception records. Uvicorn's duplicate plain-text access logging is disabled.

LogQL can filter application logs by request ID:

```logql
{job="kubernetes"} | json | request_id="<request-id>"
{job="kubernetes"} | json | logger="app.access" | status >= 500
```

LogQL queries are available through Grafana for application and infrastructure troubleshooting.

![Grafana Explore showing a structured KubeOps API access log filtered by request ID](docs/screenshots/05-loki-request-logs.png)

*A request ID is used to find the corresponding structured API log in Loki.*

### Alerting

Prometheus rule files cover:

- Autoscaling and HPA conditions.
- Node health and resource utilization.
- API availability and reliability.
- SLO and error-budget burn-rate monitoring.

Prometheus rules are validated using `promtool`.

---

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

Prometheus monitors:

- HPA conditions.
- Current and desired replicas.
- Available replicas.
- CPU utilization.
- Maximum replica utilization.
- Missing HPA metrics.

A dedicated Grafana dashboard visualizes CPU utilization, replicas, HPA conditions, and scaling capacity.

### HPA Integration Testing

The repository includes an automated live integration test:

```bash
./scripts/test_hpa_autoscaling.sh --dry-run
./scripts/test_hpa_autoscaling.sh --run
```

The live test generates bounded CPU load, observes scale-up, removes the load, and verifies automatic scale-down.

A previously verified scaling progression was:

`1 → 2 → 3 → 2 → 1`

---

## Metrics Server

Metrics Server provides resource utilization metrics required by Kubernetes autoscaling.

The deployment includes:

- Metrics Server v0.9.1.
- Kubernetes Metrics API integration.
- Kubelet serving-certificate validation using a trusted Kubernetes CA.

Useful commands:

```bash
kubectl get apiservice v1beta1.metrics.k8s.io
kubectl top nodes
kubectl top pods -A
```

The FastAPI backend also exposes:

- `/api/v1/cluster/metrics/pods` — Pod and container CPU/memory usage.
- `/api/v1/cluster/metrics/nodes` — Node CPU/memory usage and percentages of allocatable capacity.

CPU values are reported in millicores and memory in bytes. These endpoints use the read-only `metrics.k8s.io` API permissions.

---

## Security Hardening

### RBAC Least Privilege

The backend uses the `fastapi-sa` ServiceAccount and the `fastapi-cluster-reader` ClusterRole.

Permissions include:

- `get` and `list` on Pods, Services, Namespaces, Nodes, Events, and Deployments.
- `get` on Pod logs.
- No Secrets API access.
- No Kubernetes write permissions.
- Unused `watch` permissions removed.

The ClusterRoleBinding provides cluster-wide read visibility for the dashboard. This is intentional for the current platform design and remains a security consideration.

RBAC manifests are maintained under `security/rbac/`.

### Pod Security Admission

The `kubeops` namespace uses Kubernetes Pod Security Standards in **Audit** and **Warn** modes with policy version `v1.37` and the `restricted` profile.

Enforcement is not enabled.

The policy is scoped to `kubeops`; it does not change `monitoring` or `redis-lab`.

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

When enabled, cluster API endpoints require the `X-API-Key` header.

The Kubernetes deployment enables authentication with:

`KUBEOPS_AUTH_ENABLED=true`

The `KUBEOPS_API_KEYS` value is obtained from the Kubernetes Secret `kubeops-api-keys`.

API key values must never be committed to Git.

### Dependency and Image Scanning

GitHub Actions runs:

- `pip-audit` against the pinned Python dependencies in `backend/requirements.txt`.
- Trivy against the locally built backend container image.

The Trivy workflow checks HIGH and CRITICAL vulnerabilities. Pull requests are scanned without publishing images; pushes to `main` publish to GHCR after the required security checks succeed.

See [docs/security-hardening.md](docs/security-hardening.md) for security controls and follow-up items.

---

## Backend API

Local development URL:

`http://127.0.0.1:8000`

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
| GET | `/api/v1/cluster/metrics/pods` | Pod CPU and memory usage |
| GET | `/api/v1/cluster/metrics/nodes` | Node CPU and memory usage |
| GET | `/docs` | Swagger API documentation |

Cluster endpoints require an API key when authentication is enabled:

```http
X-API-Key: <your-api-key>
```

For detailed endpoint parameters, response schemas, configuration, and authentication instructions, see [backend/README.md](backend/README.md).

---

## CI/CD and GitOps

### GitHub Actions

The repository includes three main workflows:

| Workflow | Responsibility |
|---|---|
| `backend-ci.yml` | Backend unit tests, coverage enforcement, Docker image build, and Kind integration tests |
| `validation.yml` | Kubernetes manifests, autoscaling, and monitoring validation |
| `publish-image.yml` | Dependency auditing, Trivy image scanning, and GHCR publishing |

The workflows cover:

- Backend tests with pytest.
- Branch coverage reporting with `pytest-cov`; CI fails below the 95% threshold.
- Real-cluster backend integration tests using a temporary Kind cluster.
- Kubernetes manifest validation.
- Autoscaling configuration validation.
- Prometheus rule validation.
- Python dependency auditing.
- Container vulnerability scanning.
- Backend image publishing.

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

Both applications are managed through GitOps.

Synchronization safety options include `Prune=false` and `Delete=false`.

Application manifests are maintained under `infrastructure/argocd/`.

![Argo CD Applications view showing KubeOps applications and their synchronization and health status](docs/screenshots/04-argocd-applications.png)

*Argo CD application status for the KubeOps and monitoring workloads.*

---

## Backup and Disaster Recovery

KubeOps includes monitoring data backup automation, integrity verification, isolated application-level restore testing, and SSH/rsync replication to a secondary Linux VM.

### Local Monitoring Backups

The backup workflow covers four persistent monitoring components:

| Component | PVC | Requested capacity |
|---|---|---:|
| Prometheus | `prometheus-data` | 5 GiB |
| Grafana | `grafana-data` | 5 GiB |
| Loki | `loki-data` | 2 GiB |
| Alertmanager | `alertmanager-data` | 1 GiB |

Key tooling:

| File | Purpose |
|---|---|
| `scripts/backup_monitoring.sh` | Creates consistent offline PVC archives and restores original Deployment replica counts |
| `scripts/verify_monitoring_backup.sh` | Verifies SHA256 checksums and tests archive extraction |
| `scripts/run_scheduled_backup.sh` | Mounts/checks the VMware shared folder and runs backups non-interactively |
| `deploy/systemd/kubeops-monitoring-backup.service` | Systemd backup service |
| `deploy/systemd/kubeops-monitoring-backup.timer` | Daily backup schedule |

The automated local backup workflow includes:

- Daily scheduling at 02:30 VM local time.
- Up to 10 minutes of randomized execution delay.
- SHA256 checksum generation and verification.
- Automated 14-day retention.
- Recovery of original monitoring Deployment replica counts.
- Logging through systemd journal.

The backup and recovery flow is:

```mermaid
flowchart TD
    Timer[systemd Timer] --> Service[Backup Service]
    Service --> Snapshot[Archive Four Monitoring PVCs]
    Snapshot --> Checksums[Generate and Verify SHA-256]
    Checksums --> Local[Local Backup Directory]
    Local --> Replication[SSH / rsync Replication Hook]
    Replication --> Secondary[Secondary VMware VM]
    Local --> Restore[Isolated Restore Job]
    Restore --> TestPVCs[Four Replacement PVCs]
    TestPVCs --> Validation[File and Application Validation]
```


Useful commands:

```bash
# Check the next scheduled backup
systemctl list-timers kubeops-monitoring-backup.timer

# Review backup logs
sudo journalctl -u kubeops-monitoring-backup.service

# Run a manual backup
sudo systemctl start kubeops-monitoring-backup.service

# Disable the schedule
sudo systemctl disable --now kubeops-monitoring-backup.timer
```

The default backup destination is:

`/mnt/hgfs/KubeOpsBackups`

A retained snapshot, `kubeops-monitoring-20261215T230119Z`, was verified locally at 55 MB. All 17 entries in its `SHA256SUMS` manifest returned `OK`. This local integrity check is separate from the December 15 secondary-VM replication run documented below.

![Terminal output showing successful SHA-256 verification of all files in a KubeOps monitoring backup](docs/screenshots/06-backup-verification.png)

*Local backup integrity verification: all 17 manifest entries passed.*

**Storage limitation:** The VMware Shared Folder is on the same physical host as the VM. It protects against some VM-level failures, but it does not independently protect against physical host failure.

### Restore Drill

The restore drill validates recovery into replacement persistent volumes in an isolated namespace. It does not overwrite the production monitoring PVCs.

The reusable Job template is:

`deploy/disaster-recovery/restore-drill/restore-job.yaml.tpl`

Run the standard drill with:

```bash
./scripts/run_monitoring_restore_drill.sh
```

The initial restore Job object had a 900-second active deadline. Its pod was scheduled close to that deadline. The restore container nevertheless completed its extraction and exited with code `0`, but the Kubernetes Job controller recorded `DeadlineExceeded`. The old Job and its namespace were retained for inspection.

The template uses a 3600-second active deadline. A fresh isolated rerun was then performed in namespace `monitoring-restore-drill-v2`, using four new PVCs and the retained backup snapshot `kubeops-monitoring-20261215T230119Z`. The new Kubernetes Job, `monitoring-pvc-restore-v2`, reached **`Complete` (`1/1`) in 17 seconds**.

The successful rerun reported:

| Component | Files restored | Reported data size |
|---|---:|---:|
| Prometheus | 48 | 99.6 MB |
| Grafana | 112 | 22.4 MB |
| Loki | 968 | 11.5 MB |
| Alertmanager | 4 | 4.0 KB |

Additional validation confirmed:

- `GRAFANA_DATABASE_CHECK=PASS`.
- `ALERTMANAGER_STATE_CHECK=PASS`.
- `ALL_FOUR_PVC_RESTORES_VERIFIED`.
- The restore container exited with code `0`.
- All four replacement PVCs reached `Bound`.
- The Kubernetes Job reached `Complete` with `1/1` completion.
- The production monitoring PVCs and Deployments were not modified by the isolated rerun.

![Successful isolated restore validation showing all four restored components, validation checks, and completed restore Job](docs/screenshots/07-restore-validation.png)

*Isolated restore drill: all four monitoring data sets restored and the Kubernetes Job completed successfully.*

The restore script verifies the presence of Grafana `grafana.db` and Alertmanager `nflog` and `silences` files. This is file-level validation; the existence checks do not prove recovery of non-empty Alertmanager silence or notification history.

An earlier application-level validation used separate Prometheus, Grafana, Loki, and Alertmanager test pods against replacement PVCs. Prometheus completed TSDB/WAL recovery and reported ready. Loki and Alertmanager returned HTTP 200 readiness responses. Grafana initialized its server and provisioning. Optional Grafana plugin downloads returned HTTP 403 but did not prevent startup. Recovery of non-empty Alertmanager silences and notification history remains unverified.

The original restore namespace and the successful `monitoring-restore-drill-v2` namespace are retained for inspection. After reviewing the results, each isolated test namespace can be removed separately:

```bash
kubectl delete namespace monitoring-restore-drill
kubectl delete namespace monitoring-restore-drill-v2
```

These commands delete only the isolated restore-drill resources and their associated local-path volumes. Do not run cleanup until the results have been reviewed.

### Secondary-VM Backup Replication

The project includes an SSH/rsync replication workflow targeting a secondary Linux VM. The configured destination is a separate VMware guest on the same physical Windows host; this provides VM-level redundancy, not true off-host protection.

Main implementation:

`scripts/replicate_latest_monitoring_backup.sh`

Configuration template:

`deploy/disaster-recovery/backup-replication.env.example`

The workflow provides:

- SSH-encrypted transfer.
- Local SHA256 verification before transfer.
- Remote staging directory.
- Remote SHA256 verification.
- Final directory promotion after successful verification.
- Configurable remote retention, defaulting to 30 days.
- Replication after a successful local backup through systemd `ExecStartPost`.
- Preservation of local backups when remote replication fails.

The secondary-VM destination is configured. A dedicated remote account, SSH key authentication, verified SSH host key, root-owned mode-0600 configuration, and remote backup directory are in place. The installed systemd service includes the replication ExecStartPost hook.

The configured secondary destination has:
- A dedicated `kubeops-backup` account without sudo privileges.
- SSH Ed25519 key authentication and a verified host fingerprint.
- A root-owned configuration with mode `0600`.
- A dedicated writable backup directory.
- `rsync` installed on both systems.

The destination shares the physical Windows host with KubeOps; independent
off-host storage remains a future improvement.

Example manual replication command after configuration:

```bash
sudo bash scripts/replicate_latest_monitoring_backup.sh
```

The replication script verifies the local backup, transfers it to the remote staging directory, checks remote checksums, and promotes the completed directory.

Remote retention removes only old directories matching the `kubeops-monitoring-*` pattern.

**Operational status:** On December 15, 2026, a manual start of `kubeops-monitoring-backup.service` completed successfully. Backup `kubeops-monitoring-20261215T170432Z` (32 MB) was created, replicated to the secondary VMware VM through `ExecStartPost`, and passed remote SHA-256 verification for all 16 manifest entries. Local backup retention was preserved and remote retention applied. The daily timer remains enabled and active; a timer-triggered execution is still pending verification. The secondary VM shares the physical host, so true off-host protection remains outstanding.

SSH protects data in transit. At-rest encryption must be provided by the remote storage system or filesystem if required.

See [docs/backup-disaster-recovery.md](docs/backup-disaster-recovery.md) for installation, backup, verification, restore, and replication procedures.

---

## Testing and Validation

### Backend Tests

```bash
cd backend
pip install -r requirements-dev.txt
python -m pytest tests/ -v
```

Branch coverage is measured with `pytest-cov`, using two-decimal precision. The CI pipeline fails when coverage drops below 95%. Test-only dependencies are kept in `backend/requirements-dev.txt` and are not installed in the production image.

**Latest backend validation (v1.0.1):** PR #56 reported 299 passing tests and 99.89% coverage. CI continues to enforce a minimum 95% branch-coverage threshold.

The regression tests in `backend/tests/test_review_fixes.py` cover:

- Kubernetes API throttling (`429`) and `Retry-After` handling.
- Kubernetes API authentication failures (`401`).
- Missing Node information and metadata.
- Null and incomplete Pod/Node metrics responses.
- Backward compatibility of configuration constants.

Backend tests cover:

- Kubernetes API reliability and timeouts.
- Readiness and health checks.
- OpenAPI completeness.
- Pagination.
- API-key authentication.
- CORS behavior.
- Configuration validation.

### Kind Integration Tests

GitHub Actions creates a disposable Kind cluster, deploys the real backend image, applies the backend ServiceAccount and read-only RBAC, installs Metrics Server, and runs the real-cluster integration suite.

The integration tests exercise Kubernetes resource endpoints, authentication, Pod details and logs, Events, pagination, and Pod/Node resource metrics.

To run the suite manually, first deploy the backend with authentication enabled in a disposable Kind cluster, install Metrics Server, and start port-forwarding:

```bash
kubectl -n kubeops port-forward svc/kubeops-backend 8000:8000
```

In another terminal:

```bash
cd backend
pip install -r requirements-dev.txt

KUBEOPS_IT_API_URL=http://127.0.0.1:8000 \
KUBEOPS_IT_API_KEY="<test-api-key>" \
KUBECONFIG="$HOME/.kube/config" \
KUBEOPS_IT_EXPECT_METRICS=true \
python -m pytest integration_tests/ -v --no-cov
```

The test API key must match the key configured in the backend's Kubernetes Secret. `KUBECONFIG` must point to the disposable test cluster. The suite creates and deletes the dedicated `kubeops-it` namespace, so do not run it against a production cluster.

See [backend/integration_tests/README.md](backend/integration_tests/README.md) for the complete test setup and environment variables.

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

### Backup Verification

```bash
./scripts/verify_monitoring_backup.sh \
  /mnt/hgfs/KubeOpsBackups/monitoring-pvc-data-20261211T155852Z
```

The verification script checks backup checksums and archive extraction without modifying Kubernetes resources or original PVCs.

---

## Documentation

| Document | Description |
|---|---|
| [backend/README.md](backend/README.md) | API endpoints, configuration, pagination, authentication, and RBAC |
| [docs/kubernetes-reliability.md](docs/kubernetes-reliability.md) | Monitoring, SLOs, alerting, and reliability |
| [docs/stage-1-integration-e2e.md](docs/stage-1-integration-e2e.md) | Integration and E2E results |
| [docs/security-hardening.md](docs/security-hardening.md) | Security architecture and hardening controls |
| [docs/backup-disaster-recovery.md](docs/backup-disaster-recovery.md) | Monitoring backups, restore drills, and secondary-VM replication |
| [docs/architecture.md](docs/architecture.md) | System architecture and operational flows |
| [docs/demo.md](docs/demo.md) | Project demonstration and validation commands |
| [docs/local-image-gitops-deployment.md](docs/local-image-gitops-deployment.md) | Local image deployment through GitOps |
| [docs/argocd-hpa-gitops-recovery.md](docs/argocd-hpa-gitops-recovery.md) | Argo CD and HPA recovery procedures |

---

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
│   ├── integration_tests/
│   ├── Dockerfile
│   ├── pyproject.toml
│   ├── requirements.txt
│   └── requirements-dev.txt
├── deploy/
│   ├── kubernetes/
│   ├── monitoring/
│   ├── disaster-recovery/
│   │   └── restore-drill/
│   └── systemd/
├── infrastructure/
│   └── argocd/
├── security/
│   └── rbac/
├── scripts/
│   ├── tests/
│   ├── backup_monitoring.sh
│   ├── verify_monitoring_backup.sh
│   ├── run_scheduled_backup.sh
│   ├── run_monitoring_restore_drill.sh
│   ├── replicate_latest_monitoring_backup.sh
│   └── validation and integration scripts
├── docs/
│   └── screenshots/
└── .github/
    └── workflows/
```

---

## Project Highlights

KubeOps Platform demonstrates practical platform engineering across:

- **Kubernetes operations:** read-only resource visibility, diagnostics, Events, logs, and resource metrics through FastAPI.
- **GitOps and delivery:** Argo CD application management, GitHub Actions CI, Kind integration tests, and GHCR image publishing.
- **Observability and reliability:** Prometheus metrics, Grafana dashboards, Loki centralized logging, request ID correlation, Alertmanager rules, and SLO monitoring.
- **Autoscaling:** CPU-based HPA configuration with live scale-up and scale-down validation.
- **Security:** least-privilege Kubernetes RBAC, API-key authentication, restricted container settings, dependency auditing, and image scanning.
- **Backup and recovery:** scheduled monitoring backups, SHA-256 integrity verification, secondary-VM replication, and a successful isolated four-component restore drill.

KubeOps Platform v1.0.0 brings Kubernetes visibility, observability, reliability, security, and operational management together in a practical platform engineering project.
