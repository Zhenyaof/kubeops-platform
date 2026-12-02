
# KubeOps Platform

A Kubernetes cluster management and observability platform built with **FastAPI, Kubernetes, Prometheus, Grafana, and Loki**.

KubeOps provides Kubernetes resource visibility, infrastructure monitoring, centralized logging, and operational diagnostics through a unified backend and monitoring stack.

## Architecture

```text
                  Kubernetes Cluster
                         |
             +-----------+-----------+
             |                       |
        FastAPI Backend         Monitoring Stack
             |                       |
        Kubernetes API          Prometheus
             |                  /         \
     Pods, Nodes, Services   Grafana   Alertmanager
     Deployments, Events                  |
     Pod Logs                             |
             |                            |
             +---- Alloy ---- Loki -------+
                         |
                    Grafana
```

## Key Features

- Kubernetes resource and workload APIs.
- ServiceAccount authentication and RBAC.
- Pod details, container logs, and Kubernetes Events.
- Prometheus metrics collection and alert rules.
- Grafana dashboards and visualization.
- Centralized container logging with Alloy and Loki.
- Persistent monitoring and logging storage.
- Automated backend tests and manifest validation.
- GitHub Actions CI and Argo CD-based GitOps deployment.

## Technology Stack

| Area | Technologies |
|---|---|
| Backend | Python, FastAPI |
| Orchestration | Kubernetes |
| Containers | Docker, Podman |
| Monitoring | Prometheus, Node Exporter, kube-state-metrics |
| Alerting | Alertmanager |
| Visualization | Grafana |
| Logging | Grafana Alloy, Loki |
| Testing | pytest, unittest |
| CI/CD | GitHub Actions, Argo CD |
| Kubernetes Integration | Kubernetes Python Client |

## Backend API

The FastAPI backend exposes read-only Kubernetes operations.

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/health` | Health check |
| GET | `/api/v1/cluster/pods` | List Pods |
| GET | `/api/v1/cluster/nodes` | List Nodes |
| GET | `/api/v1/cluster/services` | List Services |
| GET | `/api/v1/cluster/deployments` | List Deployments |
| GET | `/api/v1/cluster/namespaces` | List Namespaces |
| GET | `/api/v1/cluster/pods/{namespace}/{pod_name}` | Pod details |
| GET | `/api/v1/cluster/pods/{namespace}/{pod_name}/logs` | Container logs |
| GET | `/api/v1/cluster/events` | Kubernetes Events |
| GET | `/docs` | Swagger API documentation |

## Security

- Dedicated Kubernetes ServiceAccount.
- Least-privilege RBAC permissions.
- No Secrets or Pod execution access for the backend.
- Non-root container execution.
- Read-only root filesystem.
- Dropped Linux capabilities.
- CPU and memory requests and limits.
- Kubernetes health probes.

## CI/CD and Deployment

- GitHub Actions runs backend tests and Kubernetes manifest validation.
- Container images are published to GitHub Container Registry (GHCR).
- Argo CD manages Kubernetes manifests through GitOps.
- The current lab deployment supports locally imported container images and manual Argo CD synchronization.

See [Local Image GitOps Deployment](docs/local-image-gitops-deployment.md) for the deployment procedure.

## Project Structure

```text
kubeops-platform/
├── backend/                 # FastAPI application and tests
├── deploy/
│   └── kubernetes/          # Kubernetes manifests
├── monitoring/              # Monitoring and logging configuration
├── scripts/                 # Validation scripts
├── docs/                    # Deployment documentation
└── .github/workflows/       # CI/CD workflows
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
pytest
```

---

**KubeOps Platform** — Kubernetes visibility, monitoring, and operational management.
