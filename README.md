# KubeOps Platform

A collaborative Kubernetes and DevOps project.

## Project Overview

KubeOps is a Kubernetes Cluster Management and Monitoring Platform.

The project uses a FastAPI backend to communicate with Kubernetes clusters and manage resources such as Pods, Nodes, Services, and Deployments.

## Development Branches

| Branch | Responsibility |
|---|---|
| `devops` | Kubernetes, Infrastructure, Security, Logging, Docker, CI/CD |
| `backend` | Python, FastAPI, API Development, Integration, Testing |

## Workflow

- `main`: Stable and integrated code.
- `devops`: Infrastructure and DevOps development.
- `backend`: Backend development.

Both developers work independently on their own branches and submit Pull Requests to `main` for integration.

## Backend Progress

The following tasks have been completed:

- [x] Initial FastAPI application setup
- [x] Health check endpoint (`GET /health`)
- [x] Separated API routes using `APIRouter`
- [x] Centralized application configuration
- [x] Created the initial Pod response schema using Pydantic
- [x] Added the Kubernetes Python client dependency
- [x] Added Kubernetes configuration loading logic for local and in-cluster environments

## Backend Structure

```text
backend/
├── app/
│   ├── api/
│   │   └── routes/
│   │       └── health.py
│   ├── core/
│   │   └── config.py
│   ├── schemas/
│   │   └── pod.py
│   ├── services/
│   │   └── kubernetes_service.py
│   └── main.py
└── requirements.txt
```

## Running the Backend

Navigate to the backend directory:

```bash
cd backend
```

Install dependencies:

```bash
pip install -r requirements.txt
```

Run the development server:

```bash
uvicorn app.main:app --reload
```

API documentation:

- Swagger UI: `http://127.0.0.1:8000/docs`
- Health check: `http://127.0.0.1:8000/health`

## Kubernetes Integration Status

The Kubernetes Python client is installed, and configuration-loading logic has been implemented.

Supported configuration modes:

- Local development: `kubeconfig`
- In-cluster deployment: Kubernetes ServiceAccount configuration

**Note:** Actual Kubernetes cluster connectivity has not yet been tested. Resource API endpoints are still under development.

## Next Steps

- [ ] Test Kubernetes API connectivity
- [ ] Implement Pods API endpoints
- [ ] Implement Nodes, Services, and Deployments endpoints
- [ ] Add error handling and validation
- [ ] Write automated tests
- [ ] Improve deployment configuration and documentation

