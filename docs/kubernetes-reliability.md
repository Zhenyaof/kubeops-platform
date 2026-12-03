
# Kubernetes Reliability

## Deployment Rollback Validation

Validated Kubernetes Deployment revision history and rollback using an isolated test Deployment in the `kubeops` namespace.

### Test Results

| Step | Result |
|---|---|
| Create test Deployment (`busybox:1.36`) | Passed |
| Update image (`busybox:latest`) | Passed |
| Verify revision history | Passed |
| Roll back to previous revision | Passed |
| Verify restored image | Passed |
| Verify readiness (1/1) | Passed |
| Remove test Deployment | Passed |

### Rollback Commands

Inspect revision history:

```bash
kubectl rollout history deployment/rollback-lab -n kubeops
```

Roll back to the previous revision:

```bash
kubectl rollout undo deployment/rollback-lab -n kubeops
```

Verify rollout:

```bash
kubectl rollout status deployment/rollback-lab -n kubeops
kubectl get deployment rollback-lab -n kubeops
```

### Production Safety

- The FastAPI Deployment was not modified.
- The rollback test used an isolated temporary Deployment.
- The test Deployment was deleted after validation.
- The FastAPI backend remained healthy with 1/1 replicas ready.

## Resource Visibility

Metrics Server `v0.9.1` manifest has been added to `deploy/kubernetes/metrics-server.yaml`.

Deployment through Argo CD is pending. The `kubectl top` commands have not yet been validated.
