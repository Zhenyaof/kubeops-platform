
# Kubernetes Health Checks

## FastAPI Health Probe Validation

Validated the Kubernetes health probe configuration and application health endpoint for the `kubeops-backend` Deployment in the `kubeops` namespace.

### Probe Configuration

| Probe | Endpoint | Period | Failure Threshold |
|---|---|---:|---:|
| Startup | `/health` | 5s | 12 |
| Readiness | `/health` | 10s | 3 |
| Liveness | `/health` | 20s | 3 |

All three probes use HTTP GET requests on container port `8000`, with a 1-second timeout.

### Validation Results

| Check | Result |
|---|---|
| Startup probe configured | Passed |
| Readiness probe configured | Passed |
| Liveness probe configured | Passed |
| Backend Pod running | Passed |
| Backend Pod readiness (1/1) | Passed |
| Kubernetes Service connectivity | Passed |
| HTTP health endpoint | Passed |

### Health Endpoint Test

The backend Service was tested using Kubernetes port forwarding:

```bash
kubectl port-forward -n kubeops svc/kubeops-backend 8000:8000
```

In another terminal:

```bash
curl -i http://localhost:8000/health
```

Expected response:

```http
HTTP/1.1 200 OK
```

```json
{
  "status": "healthy",
  "message": "KubeOps Backend is running"
}
```

### Production Safety

- No production Deployment changes were made.
- No intentional probe failures were triggered.
- The backend remained available with 1/1 replicas ready.
- Three historical container restarts were observed. Their cause remains undetermined and should not be attributed to probe failures without further evidence.

### Limitations

This validation confirms the configured probes and successful application health response. It does not simulate startup, readiness, or liveness probe failures and recovery.
