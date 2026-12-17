# KubeOps Platform — Project Demonstration

**Duration:** 10–15 minutes

## 1. Introduction

KubeOps is a Kubernetes operations and platform engineering project combining:

- FastAPI Kubernetes management API.
- Kubernetes resource visibility and diagnostics.
- Prometheus monitoring and Grafana dashboards.
- Loki centralized logging and Grafana Alloy.
- Horizontal Pod Autoscaling.
- GitOps deployment with Argo CD.
- Backup automation and disaster recovery.
- Security hardening and read-only RBAC.

## 2. Architecture

See [architecture.md](architecture.md) for the complete system architecture diagram.

## 3. Kubernetes Backend

```bash
kubectl get deployments,pods -n kubeops
kubectl get services,endpoints -n kubeops
```

Test backend health:

```bash
kubectl exec deployment/kubeops-backend -n kubeops -- python -c "import urllib.request; print(urllib.request.urlopen('http://kubeops-backend:8000/health').read().decode())"
```

Inspect backend metrics:

```bash
kubectl exec deployment/kubeops-backend -n kubeops -- python -c "import urllib.request; print(urllib.request.urlopen('http://kubeops-backend:8000/metrics').read().decode()[:2000])"
```

## 4. Monitoring and Observability

```bash
kubectl get deployments,pods -n monitoring
kubectl top nodes
kubectl top pods -n kubeops
```

Monitoring components:

| Component | Purpose |
|---|---|
| Prometheus | Metrics collection |
| Grafana | Dashboards |
| Alertmanager | Alert management |
| Loki | Log aggregation |
| Grafana Alloy | Log collection |
| Node Exporter | Node metrics |
| kube-state-metrics | Kubernetes metrics |
| Blackbox Exporter | Endpoint probing |

## 5. Horizontal Pod Autoscaling

```bash
kubectl get hpa -n kubeops
kubectl describe hpa kubeops-backend -n kubeops
```

Configuration:

| Parameter | Value |
|---|---:|
| Minimum replicas | 1 |
| Maximum replicas | 3 |
| CPU target | 70% |
| Scale-up | 1 pod / 30 seconds |
| Scale-down | 1 pod / 60 seconds |
| Stabilization | 300 seconds |

## 6. Structured Logging and Request IDs

Inspect backend logs:

```bash
kubectl logs deployment/kubeops-backend -n kubeops --since=10m
```

Example LogQL queries:

```logql
{job="kubernetes"} | json | logger="app.access"
```

Search by request ID:

```logql
{job="kubernetes"} | json | request_id="<request-id>"
```

Find HTTP errors:

```logql
{job="kubernetes"} | json | logger="app.access" | status >= 500
```

Demonstrate the request-ID flow from FastAPI through Alloy into Loki.

## 7. GitOps and Argo CD

```bash
kubectl get applications -n argocd
kubectl get deployment kubeops-backend -n kubeops -o wide
```

Explain:

1. Changes are committed to GitHub.
2. Argo CD detects repository changes.
3. Argo CD synchronizes Kubernetes manifests.
4. Kubernetes reconciles the desired workload state.
5. Application health is monitored.

## 8. Backup and Disaster Recovery

Check the scheduled backup timer:

```bash
systemctl status kubeops-monitoring-backup.timer --no-pager
```

Inspect backup history:

```bash
sudo journalctl -u kubeops-monitoring-backup.service --no-pager -n 40
```

Inspect local backup directories:

```bash
ls -lh /mnt/hgfs/KubeOpsBackups/
```

Backup workflow:

1. Capture Kubernetes configuration and Git information.
2. Stop monitoring workloads cleanly.
3. Back up the four monitoring PVC datasets.
4. Restore original deployment replicas.
5. Generate SHA-256 checksums.
6. Verify local backup integrity.
7. Replicate through SSH/rsync.
8. Verify remote checksums.
9. Apply remote retention.

### Verified backup

Backup:

`kubeops-monitoring-20261215T170432Z`

Size: 32 MB.

| Check | Result |
|---|---|
| Prometheus backup | PASS |
| Grafana backup | PASS |
| Loki backup | PASS |
| Alertmanager backup | PASS |
| Local SHA-256 verification | PASS |
| SSH/rsync replication | PASS |
| Remote SHA-256 verification | 16/16 |
| Remote retention | PASS |
| Original workloads restored | PASS |

## 9. Restore Validation

| Component | Restored data |
|---|---:|
| Prometheus | 89 MB |
| Grafana | 1.3 MB |
| Loki | 7.5 MB |
| Alertmanager | 4 KB |

All four applications were started against their corresponding restored PVCs.

The original production PVCs were preserved.

## 10. Security and Reliability

Explain:

- Dedicated Kubernetes ServiceAccount.
- Least-privilege RBAC.
- Read-only management operations.
- API authentication.
- Non-root application container.
- Container security context and seccomp.
- Resource requests and limits.
- Readiness and liveness probes.
- API retries and timeouts.
- Automated testing and coverage enforcement.

## 11. CI/CD and Testing

The backend integration pipeline includes:

- pytest unit and integration tests.
- pytest-cov.
- 95% minimum branch coverage threshold.
- Kind-based Kubernetes integration tests.
- GitHub Actions.
- Kubernetes manifest validation.

## 12. Known Limitations

1. The secondary backup VM shares the physical host.
2. Independent physical-host or cloud backup remains a future improvement.
3. Optional Grafana plugin downloads returned HTTP 403 during restore validation, but Grafana started successfully.
4. Non-empty Alertmanager silence and notification-state recovery has not been demonstrated.

## 13. Final Platform Validation

Validated on December 15, 2026.

| Validation | Result |
|---|---|
| Backend deployment | PASS |
| Monitoring deployments | PASS |
| Argo CD applications | PASS |
| HPA and CPU metrics | PASS |
| Metrics Server | PASS |
| Kubernetes Service routing | PASS |
| FastAPI health endpoint | PASS |
| Prometheus scraping | PASS |
| JSON request-ID logging | PASS |
| Loki request-ID querying | PASS |
| Backup and replication | PASS |
| Remote checksum verification | PASS |

## 14. Conclusion

KubeOps demonstrates an integrated Kubernetes operations platform covering backend engineering, Kubernetes management, platform engineering, GitOps, observability, autoscaling, security, reliability, backup and disaster recovery.
