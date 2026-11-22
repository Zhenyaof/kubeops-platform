# KubeOps Platform

A collaborative Kubernetes and DevOps project.

## Project Overview

KubeOps is a Kubernetes Cluster Management and Monitoring Platform.

The project uses a FastAPI backend to communicate with Kubernetes clusters and retrieve information about Kubernetes resources such as Pods and Nodes.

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
- [x] Kubernetes Python client integration
- [x] Local kubeconfig and in-cluster configuration support
- [x] Pods API endpoint (`GET /api/v1/pods`)
- [x] Nodes API endpoint (`GET /api/v1/nodes`)
- [x] Kubernetes API error handling and logging
- [x] Automated tests for Health, Pods, and Nodes
- [x] Verified backend integration with a real Kubernetes cluster

## Backend Structure

```text
backend/
├── app/
│   ├── api/
│   │   └── routes/
│   │       ├── health.py
│   │       ├── pods.py
│   │       └── nodes.py
│   ├── core/
│   │   └── config.py
│   ├── schemas/
│   │   ├── pod.py
│   │   └── node.py
│   ├── services/
│   │   └── kubernetes_service.py
│   └── main.py
├── tests/
│   ├── test_health.py
│   ├── test_pods.py
│   └── test_nodes.py
└── requirements.txt
```

## API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| GET | `/health` | Backend health check |
| GET | `/api/v1/pods` | Retrieve Pods from Kubernetes |
| GET | `/api/v1/nodes` | Retrieve Kubernetes Nodes |
| GET | `/docs` | Interactive API documentation |

## Running the Backend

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

API documentation:

- Swagger UI: `http://127.0.0.1:8000/docs`
- Health check: `http://127.0.0.1:8000/health`

## Kubernetes Integration

The backend supports two Kubernetes configuration modes:

- Local development: Uses the local kubeconfig file.
- In-cluster deployment: Uses Kubernetes ServiceAccount credentials.

The backend has been tested against a real Kubernetes cluster.

Verified functionality:

- Health endpoint returns HTTP 200.
- Pods endpoint successfully retrieves cluster Pods.
- Nodes endpoint successfully retrieves cluster Nodes.
- Kubernetes RBAC permissions are enforced.
- Unauthorized access to Secrets is denied with HTTP 403.

## Testing

Automated tests are implemented using pytest.

Run the tests from the backend directory:

```bash
python -m pytest -v
```

All 6 automated tests passed during the latest verification.

## Future Improvements

- [ ] Implement Services API
- [ ] Implement Deployments API
- [ ] Add further resource management endpoints
- [ ] Expand automated test coverage
- [ ] Improve API documentation and validation


