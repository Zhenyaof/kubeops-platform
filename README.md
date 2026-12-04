# KubeOps Platform

A Kubernetes cluster management and observability platform built with **FastAPI, Kubernetes, Prometheus, Grafana, and Loki**.

KubeOps provides Kubernetes resource visibility, infrastructure monitoring, centralized logging, operational diagnostics, and automated workload scaling through an integrated cloud-native platform.

## Architecture

```text
                         Kubernetes Cluster
                                |
              +-----------------+-----------------+
              |                                   |
        FastAPI Backend                     Monitoring Stack
              |                                   |
       Kubernetes API                       Prometheus
              |                          /       |       \
       Pods, Nodes, Services          Grafana  Alertmanager  KSM
       Deployments, Namespaces                    |
       Events and Pod Logs                  HPA Alerts
                                                  |
       Metrics Server                    Node Exporter
              |                                   |
       Kubernetes Metrics                  Alloy -> Loki
              |                                   |
              +------------- Grafana -------------+
```

## Key Features

### Kubernetes Management
- FastAPI backend integrated with the Kubernetes Python client.
- Kubernetes resource visibility through REST APIs.
- Pod details and container log retrieval.
- Kubernetes Events and workload information.
- Dedicated ServiceAccount and RBAC permissions.

### Monitoring and Observability
- Prometheus metrics collection.
- Node Exporter and kube-state-metrics.
- Grafana dashboards and visualization.
- Alertmanager integration and Prometheus alert rules.
- Centralized container logging with Grafana Alloy and Loki.
- Persistent storage for monitoring and logging components.

### Resource Management and Autoscaling
- Kubernetes Metrics Server integration.
- Verified kubelet TLS communication using a Kubernetes-issued serving certificate.
- Horizontal Pod Autoscaler (HPA) for the FastAPI backend.
- CPU-based scaling with a 70% utilization target.
- Controlled scale-up and scale-down policies.
- Prometheus alerts for autoscaling conditions.
- Dedicated Grafana backend autoscaling dashboard.

### Automation and Delivery
- Automated backend tests with pytest.
- Kubernetes manifest validation.
- Autoscaling configuration validation.
- GitHub Actions CI workflows.
- Container image publishing to GitHub Container Registry (GHCR).
- Argo CD-based GitOps deployment.

## Technology Stack

| Area | Technologies |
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

Base URL (local development):

`http://127.0.0.1:8000`

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/health` | Backend health check |
| GET | `/api/v1/cluster/pods` | List Pods |
| GET | `/api/v1/cluster/nodes` | List Nodes |
| GET | `/api/v1/cluster/services` | List Services |
| GET | `/api/v1/cluster/deployments` | List Deployments |
| GET | `/api/v1/cluster/namespaces` | List Namespaces |
| GET | `/api/v1/cluster/pods/{namespace}/{pod_name}` | Pod details |
| GET | `/api/v1/cluster/pods/{namespace}/{pod_name}/logs` | Container logs |
| GET | `/api/v1/cluster/events` | Kubernetes Events |
| GET | `/docs` | Swagger API documentation |

## Kubernetes Autoscaling

The backend is configured with a Kubernetes Horizontal Pod Autoscaler using `autoscaling/v2`.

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

The autoscaling configuration is designed to provide controlled scaling while reducing unnecessary scale-down events.

### Autoscaling Observability

The monitoring stack includes additional Kubernetes state metrics and Prometheus alert rules for:

- HPA reaching maximum replicas.
- HPA being unable to scale.
- Backend having no available replicas.
- Backend replicas becoming unavailable.
- HPA metrics becoming unavailable.

A dedicated Grafana dashboard, **KubeOps - Backend Autoscaling**, provides five panels:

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
- A Kubernetes-issued kubelet serving certificate with hostname and IP SANs.
- A trusted Kubernetes CA mounted into Metrics Server.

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
- Container resource requests and limits.
- Kubernetes health probes.
- Read-only root filesystem and dropped Linux capabilities where configured.
- Read-only kubeconfig mounting for local container-based development.

## CI/CD and GitOps

### GitHub Actions

Three workflows automate project validation and delivery:

| Workflow | Responsibility |
|---|---|
| `backend-ci.yml` | Backend tests and Docker image build |
| `validation.yml` | Kubernetes manifest and autoscaling configuration validation |
| `publish-image.yml` | Publish backend container images to GHCR |

The backend CI workflow installs the Python dependencies, runs pytest, and builds the backend container image.

The validation workflow checks Kubernetes manifests and additional autoscaling and observability configuration.

The autoscaling validation script performs six checks:

1. HPA configuration and scaling behavior.
2. kube-state-metrics collectors and RBAC.
3. Prometheus alert rule configuration.
4. Grafana dashboard JSON.
5. Argo CD replica protection configuration.
6. Autoscaling test script syntax.

### GitHub Container Registry

The backend publishing workflow publishes images to:

`ghcr.io/zhenyaof/kubeops-backend`

The workflow supports commit-SHA and `latest` image tags.

### Argo CD

Argo CD manages the Kubernetes manifests through GitOps.

Current Application configuration:

| Setting | Value |
|---|---|
| Application | `kubeops-app` |
| Repository | `https://github.com/Zhenyaof/kubeops-platform.git` |
| Target revision | `main` |
| Manifest path | `deploy/kubernetes` |

The Application includes replica-difference protection for the backend Deployment so that HPA-managed replica counts are not unintentionally overwritten during synchronization.

The current Application source path is `deploy/kubernetes`. Monitoring manifests are maintained separately under `deploy/monitoring`.

See [Argo CD HPA GitOps Recovery](docs/argocd-hpa-gitops-recovery.md) for recovery configuration.

See [Local Image GitOps Deployment](docs/local-image-gitops-deployment.md) for the local image deployment procedure.

## Testing and Validation

### Backend Tests

Install dependencies and run the backend test suite:

```bash
cd backend
pip install -r requirements.txt
pytest tests/ -v
```

### Kubernetes Manifest Validation

From the repository root:

```bash
python scripts/validate_manifests.py
```

### Autoscaling Configuration Validation

```bash
python scripts/validate_autoscaling.py
```

### HPA Integration Test

The HPA test script supports a safe dry-run mode and an explicit live test mode.

Check the script without generating load:

```bash
./scripts/test_hpa_autoscaling.sh --dry-run
```

Run the live autoscaling integration test:

```bash
./scripts/test_hpa_autoscaling.sh --run
```

The live test generates controlled CPU load, checks scale-up behavior, verifies backend health, and checks scale-down behavior. Run it only in an environment where temporary CPU load is acceptable.

## Project Structure

```text
kubeops-platform/
├── backend/
│   ├── app/
│   │   ├── api/
│   │   └── core/
│   ├── tests/
│   └── requirements.txt
├── deploy/
│   ├── kubernetes/
│   │   ├── fastapi-deployment.yaml
│   │   ├── fastapi-service.yaml
│   │   ├── kubeops-backend-hpa.yaml
│   │   ├── metrics-server.yaml
│   │   └── metrics-server-kubelet-ca.yaml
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
│   ├── validate_manifests.py
│   └── tests/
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

`http://127.0.0.1:8000/docs`

Run backend tests:

```bash
pytest tests/ -v
```

## Project Status

KubeOps has progressed through the following development milestones:

- [x] FastAPI Kubernetes management backend.
- [x] Kubernetes RBAC and ServiceAccount integration.
- [x] Pod, Node, Service, Deployment and Namespace APIs.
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
- [x] Automated autoscaling test and CI validation.

---

**KubeOps Platform** — Kubernetes visibility, observability, and operational management.
