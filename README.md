# KubeOps Platform

A Kubernetes cluster management, observability, and automation platform built with **FastAPI, Kubernetes, Prometheus, Grafana, Loki, and Argo CD**.

KubeOps provides Kubernetes resource visibility, infrastructure monitoring, centralized logging, operational diagnostics, automated workload scaling, and GitOps-based deployment management.

## Architecture

```text
                       Kubernetes Cluster
                              |
              +---------------+----------------+
              |                                |
        FastAPI Backend                  Monitoring Stack
              |                                |
       Kubernetes API                    Prometheus
              |                         /      |       \
       Pods, Nodes, Services          Grafana Alertmanager KSM
       Deployments, Namespaces                  |
       Events and Pod Logs                HPA Alerts
              |
        Metrics Server                    Node Exporter
              |                                |
       Kubernetes Metrics              Alloy --> Loki
              |                                |
              +------------ Grafana -----------+
                              |
                         Argo CD
                              |
                       GitHub Repository
```

## Key Features

### Kubernetes Management

- FastAPI backend integrated with the Kubernetes Python client.
- Kubernetes resource visibility through REST APIs.
- Pod details and container log retrieval.
- Kubernetes Events and workload information.
- Dedicated ServiceAccount and RBAC permissions.
- Read-only Kubernetes operational endpoints.

### Monitoring and Observability

- Prometheus metrics collection.
- Node Exporter and kube-state-metrics.
- Grafana dashboards and visualization.
- Alertmanager integration.
- Prometheus infrastructure and autoscaling alert rules.
- Centralized container logging with Grafana Alloy and Loki.
- Persistent monitoring and logging storage.

### Resource Management and Autoscaling

- Kubernetes Metrics Server integration.
- Kubelet TLS certificate validation.
- Horizontal Pod Autoscaler (HPA) for the FastAPI backend.
- CPU-based autoscaling with a 70% utilization target.
- Controlled scale-up and scale-down policies.
- Prometheus alerts for autoscaling conditions.
- Dedicated Grafana backend autoscaling dashboard.
- Automated HPA integration testing.

### Automation and Delivery

- Automated backend tests with pytest.
- Kubernetes manifest validation.
- Autoscaling configuration validation.
- GitOps runtime state validation.
- GitHub Actions CI workflows.
- Container image publishing to GitHub Container Registry (GHCR).
- Argo CD-based GitOps deployment.

## Technology Stack

| Category | Technologies |
|---|---|
| Backend | Python, FastAPI |
| Orchestration | Kubernetes |
| Container Runtime | containerd |
| Container Tools | Docker, Podman |
| Kubernetes Integration | Kubernetes Python Client |
| Metrics | Prometheus, Metrics Server |
| Kubernetes Metrics | kube-state-metrics |
| Infrastructure Metrics | Node Exporter |
| Alerting | Alertmanager, Prometheus Rules |
| Visualization | Grafana |
| Logging | Grafana Alloy, Loki |
| Testing | pytest, unittest, Bash |
| CI/CD | GitHub Actions, GHCR |
| GitOps | Argo CD |

## Backend API

The FastAPI backend exposes read-only Kubernetes operations.

Local development URL:

```text
http://127.0.0.1:8000
```

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/health` | Liveness check |
| GET | `/ready` | Readiness check (Kubernetes API reachable) |
| GET | `/api/v1/cluster/pods` | List Pods |
| GET | `/api/v1/cluster/pods/{namespace}/{pod_name}` | Pod details |
| GET | `/api/v1/cluster/pods/{namespace}/{pod_name}/logs` | Pod logs |
| GET | `/api/v1/cluster/nodes` | List Nodes |
| GET | `/api/v1/cluster/services` | List Services |
| GET | `/api/v1/cluster/deployments` | List Deployments with rollout status |
| GET | `/api/v1/cluster/namespaces` | List Namespaces |
| GET | `/api/v1/cluster/events` | List Events |
| GET | `/docs` | Swagger API documentation |

See [backend/README.md](backend/README.md) for parameters, pagination, error responses, configuration, authentication, required RBAC permissions and the Secrets policy.

## Kubernetes Autoscaling

The FastAPI backend is configured with a Kubernetes Horizontal Pod Autoscaler using `autoscaling/v2`.

### HPA Configuration

| Parameter | Configuration |
|---|---|
| Target workload | `kubeops-backend` |
| Namespace | `kubeops` |
| Minimum replicas | 1 |
| Maximum replicas | 3 |
| Scaling metric | CPU utilization |
| CPU utilization target | 70% |
| Scale-up stabilization | 0 seconds |
| Scale-up policy | 1 Pod per 30 seconds |
| Scale-down stabilization | 300 seconds |
| Scale-down policy | 1 Pod per 60 seconds |

The configuration provides controlled workload scaling while reducing unnecessary scale-down events.

### Autoscaling Observability

Prometheus and kube-state-metrics provide monitoring for:

- HPA reaching maximum replicas.
- HPA being unable to scale.
- Backend having no available replicas.
- Backend replicas becoming unavailable.
- HPA metrics becoming unavailable.

A dedicated Grafana dashboard, **KubeOps - Backend Autoscaling**, contains five panels:

1. CPU utilization versus target.
2. Backend replica counts.
3. Desired versus available replicas.
4. HPA conditions.
5. HPA maximum capacity utilization.

## Metrics Server

Metrics Server provides resource utilization metrics required by Kubernetes autoscaling.

The deployment includes:

- Metrics Server v0.9.1.
- Kubernetes Metrics API integration.
- Kubelet serving certificate validation.
- Kubernetes-issued kubelet serving certificate.
- Trusted Kubernetes CA mounted into Metrics Server.

Validation commands:

```bash
kubectl get apiservice v1beta1.metrics.k8s.io
kubectl top nodes
kubectl top pods -A
```

## Monitoring and Logging

The monitoring stack is deployed using Kubernetes manifests under `deploy/monitoring`.

| Component | Purpose |
|---|---|
| Prometheus | Metrics collection and querying |
| Alertmanager | Alert management |
| Grafana | Dashboards and visualization |
| kube-state-metrics | Kubernetes object state metrics |
| Node Exporter | Node-level metrics |
| Loki | Log aggregation and storage |
| Grafana Alloy | Log collection and forwarding |

Prometheus alert rules cover infrastructure health and backend autoscaling conditions.

Loki and Alloy provide centralized container log collection, with Grafana used for log exploration.

## Security

The platform incorporates Kubernetes and container security practices:

- Dedicated Kubernetes ServiceAccount.
- Least-privilege RBAC permissions.
- No Secrets or Pod execution access for the backend.
- Non-root container execution.
- Read-only root filesystem and dropped Linux capabilities where configured.
- CPU and memory requests and limits.
- Kubernetes health probes.
- Read-only kubeconfig mounting for local container-based development.

## CI/CD and GitOps

### GitHub Actions

Three workflows automate project validation and delivery.

| Workflow | Responsibility |
|---|---|
| `backend-ci.yml` | Backend tests and Docker image build |
| `validation.yml` | Kubernetes manifest, autoscaling, and GitOps validator checks |
| `publish-image.yml` | Publish backend container images to GHCR |

The validation workflow performs:

- Kubernetes manifest validation.
- Manifest validator unit tests.
- HPA test harness unit tests.
- Autoscaling configuration validation.
- Python syntax checks.

The backend CI workflow installs dependencies, runs pytest, builds the backend image, and verifies the image.

### GitHub Container Registry

The backend publishing workflow publishes images to:

```text
ghcr.io/zhenyaof/kubeops-backend
```

The workflow supports commit-SHA and `latest` image tags.

### Argo CD

Argo CD manages Kubernetes manifests through GitOps.

Current Application configuration:

| Setting | Value |
|---|---|
| Application | `kubeops-app` |
| Repository | `https://github.com/Zhenyaof/kubeops-platform.git` |
| Target revision | `main` |
| Manifest path | `deploy/kubernetes` |

The Application includes replica-difference protection for the backend Deployment so that HPA-managed replica counts are not unintentionally overwritten during synchronization.

Monitoring manifests are maintained separately under `deploy/monitoring`.

The Argo CD Application configuration is maintained at:

```text
infrastructure/argocd/kubeops-app.yaml
```

This configuration is outside the Application's current source path and must be managed separately.

## Verified GitOps Runtime Validation

KubeOps includes a read-only runtime validation script:

```bash
python3 scripts/validate_gitops_state.py
```

The script verifies:

1. Argo CD Application synchronization status.
2. Argo CD Application health.
3. Expected repository, branch, and manifest path.
4. Presence of managed Argo CD resources.
5. Synchronization of all managed resources.
6. HPA Argo CD tracking annotation.
7. Live HPA specification against the Git manifest.
8. HPA scaling conditions and available metrics.
9. HPA current and desired replica boundaries.
10. Backend Deployment readiness.

The runtime validator does not modify Kubernetes resources.

### Verified Runtime Result

All 10 GitOps runtime checks passed in the local Kubernetes lab.

The Argo CD HPA tracking issue was also resolved through the Argo CD dashboard by synchronizing the affected HPA resource individually.

After recovery:

- Argo CD Application status: `Synced`
- Argo CD Application health: `Healthy`
- HPA resource status: `Synced`
- All 15 managed resources: `Synced`
- HPA tracking annotation: restored

## HPA Integration Testing

KubeOps includes an automated integration test for verifying actual Kubernetes workload scaling.

### Test Script

```text
scripts/test_hpa_autoscaling.sh
```

The script supports two execution modes.

### Dry Run

```bash
./scripts/test_hpa_autoscaling.sh --dry-run
```

The dry run verifies:

- HPA configuration.
- CPU utilization target.
- Kubernetes Pod metrics availability.
- Backend Pod readiness.
- Backend health endpoint.

No CPU load is generated and no scaling test is started.

### Live Integration Test

```bash
./scripts/test_hpa_autoscaling.sh --run
```

The live test:

1. Verifies HPA configuration and backend health.
2. Generates bounded CPU load inside a backend container.
3. Waits for HPA scale-up.
4. Verifies that the requested replicas become Ready.
5. Stops CPU load after the configured duration.
6. Checks backend health.
7. Waits for automatic scale-down.
8. Verifies final backend health.

### Default Test Parameters

| Parameter | Default |
|---|---:|
| CPU load duration | 180 seconds |
| Scale-up timeout | 240 seconds |
| Scale-down timeout | 900 seconds |
| Poll interval | 10 seconds |

The script supports configurable namespaces, Deployment names, HPA names, Pod selectors, container names, CPU targets, and timeout values.

It also includes process cleanup and interruption handling.

### Verified Live HPA Test

The live integration test was successfully executed against the local Kubernetes cluster.

<pre>
1 replica
   |
   v
2 replicas
   |
   v
3 replicas
   |
   v
2 replicas
   |
   v
1 replica
</pre>

**Verified scaling progression: `1 → 2 → 3 → 2 → 1`**

Observed results:

- HPA detected CPU pressure.
- Scale-up reached three replicas.
- All three replicas became Ready.
- Bounded CPU load completed.
- HPA automatically scaled down to one replica.
- Final backend health checks passed.

Final test output:

```text
PASS: HPA scale-up, scale-down and backend health verified.
```

This validates actual Kubernetes autoscaling behavior rather than only static manifest configuration.

## Automated HPA Test Harness

The project includes a dedicated Python unittest suite:

```text
scripts/tests/test_hpa_autoscaling.py
```

The tests use a simulated `kubectl` executable to validate the HPA test script without generating real CPU load or modifying the Kubernetes cluster.

Run the suite:

```bash
python3 -m unittest discover \
  -s scripts/tests \
  -p 'test_hpa_autoscaling.py' -v
```

The seven test cases cover:

1. Successful dry-run.
2. Invalid command arguments.
3. Incorrect CPU target.
4. Unavailable Pod metrics.
5. Unready backend Pod.
6. Backend health failure.
7. Missing kubectl executable.

**Verified result: 7/7 tests passed.**

Manifest validator tests:

```bash
python3 -m unittest discover \
  -s scripts/tests \
  -p 'test_validate_manifests.py' -v
```

**Verified result: 4/4 tests passed.**

GitHub Actions executes these test suites independently for clearer CI reporting.

Note: Live HPA testing and GitOps runtime validation require access to the local Kubernetes lab cluster and are not executed on standard GitHub-hosted runners.

## Testing and Validation

### Backend Tests

Install dependencies:

```bash
cd backend
pip install -r requirements.txt
```

Run backend tests:

```bash
python -m pytest tests/ -v
```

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

### HPA Test Harness Unit Tests

```bash
python3 -m unittest discover \
  -s scripts/tests \
  -p 'test_hpa_autoscaling.py' -v
```

### HPA Integration Test

Preflight:

```bash
./scripts/test_hpa_autoscaling.sh --dry-run
```

Live test:

```bash
./scripts/test_hpa_autoscaling.sh --run
```

The live test generates temporary CPU load. Execute it only in an environment where this load is acceptable.

## Project Structure

```text
kubeops-platform/
├── backend/
│   ├── app/
│   │   ├── api/
│   │   └── core/
│   ├── tests/
│   ├── Dockerfile
│   └── requirements.txt
├── deploy/
│   ├── kubernetes/
│   │   ├── fastapi-deployment.yaml
│   │   ├── fastapi-service.yaml
│   │   ├── kubeops-backend-hpa.yaml
│   │   ├── metrics-server.yaml
│   │   ├── metrics-server-kubelet-ca.yaml
│   │   ├── nginx-configmap.yaml
│   │   └── nginx-deployment.yaml
│   └── monitoring/
│       ├── prometheus.yaml
│       ├── prometheus-alert-rules.yaml
│       ├── grafana.yaml
│       ├── grafana-dashboard.yaml
│       ├── alertmanager.yaml
│       ├── kube-state-metrics.yaml
│       ├── node-exporter.yaml
│       ├── loki.yaml
│       ├── alloy.yaml
│       └── namespace.yaml
├── docs/
│   ├── argocd-hpa-gitops-recovery.md
│   ├── kubernetes-health-checks.md
│   ├── kubernetes-reliability.md
│   └── local-image-gitops-deployment.md
├── infrastructure/
│   └── argocd/
│       └── kubeops-app.yaml
├── scripts/
│   ├── test_hpa_autoscaling.sh
│   ├── validate_autoscaling.py
│   ├── validate_gitops_state.py
│   ├── validate_manifests.py
│   └── tests/
│       ├── test_validate_manifests.py
│       └── test_hpa_autoscaling.py
└── .github/
    └── workflows/
        ├── backend-ci.yml
        ├── publish-image.yml
        └── validation.yml
```

## Development

Run the backend locally:

```bash
cd backend
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Open the API documentation:

```text
http://127.0.0.1:8000/docs
```

Run backend tests:

```bash
python -m pytest tests/ -v
```

## Project Status

Completed development milestones:

- [x] FastAPI Kubernetes management backend.
- [x] Kubernetes RBAC and ServiceAccount integration.
- [x] Pod, Node, Service, Deployment, and Namespace APIs.
- [x] Kubernetes Events and Pod Logs APIs.
- [x] Prometheus and Alertmanager integration.
- [x] Grafana dashboards.
- [x] Centralized logging with Alloy and Loki.
- [x] Automated Kubernetes manifest validation.
- [x] Backend CI and container image publishing.
- [x] Argo CD GitOps integration.
- [x] Metrics Server and Kubernetes resource metrics.
- [x] HPA-based backend autoscaling.
- [x] Autoscaling Prometheus alerts and Grafana dashboard.
- [x] Automated autoscaling configuration validation.
- [x] Argo CD HPA tracking recovery.
- [x] GitOps runtime state validator.
- [x] Improved HPA integration test harness.
- [x] Automated HPA test harness unit tests.
- [x] GitHub Actions integration for HPA testing.
- [x] Successful live HPA scale-up and scale-down verification.

---

**KubeOps Platform** — Kubernetes visibility, observability, reliability, and operational management.
