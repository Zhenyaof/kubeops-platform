# Kubernetes Reliability

This document describes reliability validation, observability, service level objectives, alerting, operational troubleshooting, and GitOps recovery procedures for the KubeOps platform.

## 1. Deployment Rollback Validation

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

- The FastAPI Deployment was not modified during the rollback test.
- The rollback test used an isolated temporary Deployment.
- The test Deployment was deleted after validation.
- The FastAPI backend remained healthy with 1/1 replicas ready.

## 2. Resource Visibility

Metrics Server `v0.9.1` manifest has been added to `deploy/kubernetes/metrics-server.yaml`.

Deployment through Argo CD is pending. The `kubectl top` commands have not yet been validated.

## 3. Monitoring Architecture

The monitoring stack is defined under `deploy/monitoring`.

| Component | Responsibility |
|---|---|
| Prometheus | Metrics collection, recording rules, and alert evaluation |
| Alertmanager | Alert routing and notification management |
| Grafana | Monitoring dashboards and reliability visualization |
| Blackbox Exporter | Synthetic HTTP availability checks |
| Node Exporter | Node-level operating system metrics |
| kube-state-metrics | Kubernetes object and workload metrics |
| Loki | Log aggregation |
| Alloy | Log collection and forwarding |

### 3.1 FastAPI Metrics

The FastAPI application exposes Prometheus metrics at `/metrics`.

The Prometheus FastAPI Instrumentator collects request counters and request-duration histograms. The metrics endpoint is excluded from request instrumentation to avoid self-observation noise.

The Kubernetes Pod template uses these scrape annotations:

```yaml
prometheus.io/scrape: "true"
prometheus.io/path: "/metrics"
prometheus.io/port: "8000"
```

Prometheus discovers annotated Pods and attaches namespace and application labels to collected metrics.

### 3.2 Synthetic Availability Monitoring

Blackbox Exporter provides an independent HTTP availability signal.

The configured backend health target is:

`http://kubeops-backend.kubeops.svc.cluster.local:8000/health`

The `http_2xx` module:

- Uses HTTP GET.
- Expects HTTP status code 200.
- Uses a five-second timeout.
- Prefers IPv4.

Prometheus scrapes the exporter every 30 seconds through `blackbox-exporter.monitoring.svc.cluster.local:9115`.

The `probe_success` metric represents the result:

- `1`: the HTTP probe succeeded.
- `0`: the HTTP probe failed.

The recording rule preserves failed probe observations as zero when the target is still discoverable but the probe fails.

The Blackbox Exporter Deployment also uses a non-root user, a read-only root filesystem, dropped Linux capabilities, and no automatically mounted ServiceAccount token.

### 3.3 Grafana Reliability Dashboard

The dashboard is named **KubeOps - API Reliability & SLO**. It contains nine panels covering:

1. Seven-day API availability.
2. Seven-day latency compliance.
3. Availability error budget remaining.
4. Latency error budget remaining.
5. API request rate.
6. HTTP 5xx error ratio.
7. Requests completed within 500 ms.
8. Availability error-budget burn rate.
9. Latency error-budget burn rate.

The dashboard is provisioned through the existing Grafana dashboard ConfigMap.

## 4. Service Level Objectives

The reliability configuration defines two API objectives.

| SLI | Objective | Error Budget |
|---|---:|---:|
| Synthetic API availability | 99.5% | 0.5% |
| API requests completed within 500 ms | 95% | 5% |

### 4.1 Availability SLI

Availability is calculated from successful synthetic HTTP probes over a rolling seven-day window:

```text
Availability = Successful probe samples / Total probe samples
```

The configured scrape interval is 30 seconds. A complete seven-day window contains approximately 20,160 expected samples.

The availability recording rule requires at least 19,959 samples (approximately 99% coverage) before publishing the seven-day availability SLI.

When coverage is insufficient, the availability SLI is withheld rather than treating missing telemetry as successful availability.

### 4.2 Latency SLI

Latency compliance is calculated from FastAPI request-duration histograms. It measures the proportion of observed API requests completed within 500 milliseconds over seven days.

The `/health` and `/metrics` handlers are excluded from the request-level SLI.

The latency SLI depends on actual application traffic. An absence of requests or missing histogram data must not be interpreted as proof that the latency objective is met.

### 4.3 Error Budgets

The error budget represents the maximum unreliability permitted by each SLO.

For availability:

```text
Error budget = 1 - 0.995 = 0.005 (0.5%)
```

For latency compliance:

```text
Error budget = 1 - 0.95 = 0.05 (5%)
```

Burn-rate alerts detect when observed failures consume the available error budget faster than the sustainable rate.

### 4.4 Retention Limitation

Prometheus currently uses seven-day TSDB retention. The configured seven-day SLO window is aligned with the current retention policy.

Longer historical SLO analysis requires a separate retention and storage-capacity assessment.

## 5. Alerting and Error Budget Monitoring

Prometheus rules are grouped into node, autoscaling, and API reliability rule files.

### 5.1 API Reliability Alerts

| Alert | Severity | Condition |
|---|---|---|
| KubeopsAPIProbeMissing | Critical | No synthetic probe samples for five minutes |
| KubeopsAPIProbeCoverageLow | Warning | Mature seven-day history has less than 99% coverage |
| KubeopsAPIAvailabilitySLOBreach | Warning | Seven-day availability below 99.5% |
| KubeopsAPILatencySLOBreach | Warning | Seven-day latency compliance below 95% |
| KubeopsAPIAvailabilityFastBurn | Critical | Availability error rate above 3% over both 5m and 1h |
| KubeopsAPIAvailabilitySlowBurn | Warning | Availability error rate above 1.5% over both 30m and 6h |
| KubeopsAPILatencyFastBurn | Critical | Requests exceeding 500 ms above 30% over both 5m and 1h |
| KubeopsAPILatencySlowBurn | Warning | Requests exceeding 500 ms above 15% over both 30m and 6h |

The probe-missing alert detects missing synthetic telemetry. The coverage alert detects insufficient data after the seven-day history has matured. These alerts are separate from alerts that detect actual probe failures.

Fast-burn and slow-burn alerts use multiple evaluation windows to distinguish rapid incidents from sustained degradation.

### 5.2 Infrastructure and Autoscaling Alerts

Additional Prometheus rules monitor:

- High node CPU utilization.
- High node memory utilization.
- Low node disk space.
- Monitoring target availability.
- Kubernetes container restarts.
- HPA maximum replica utilization.
- HPA scaling failures.
- Backend unavailable replicas.
- Missing HPA metrics.

## 6. Monitoring Troubleshooting

The following commands are intended for use after the monitoring Application has been deployed and its resources are available.

### 6.1 Inspect Monitoring Workloads

```bash
kubectl get pods -n monitoring
kubectl get deployments,daemonsets,services -n monitoring
kubectl get pvc -n monitoring
```

Check Prometheus targets through its UI or API. Useful Prometheus queries include:

```promql
up
```

```promql
probe_success{job="kubeops-backend-probe"}
```

```promql
kubeops:api_availability:ratio_7d
```

```promql
kubeops:api_latency_compliance:ratio_7d
```

### 6.2 Investigate a Failed Synthetic Probe

Inspect the exporter:

```bash
kubectl get pods -n monitoring -l app=blackbox-exporter
kubectl logs -n monitoring deployment/blackbox-exporter
```

Inspect the backend Service and endpoints:

```bash
kubectl get svc kubeops-backend -n kubeops
kubectl get endpoints kubeops-backend -n kubeops
kubectl get pods -n kubeops -l app.kubernetes.io/name=kubeops-backend
```

Check backend logs:

```bash
kubectl logs -n kubeops deployment/kubeops-backend --tail=100
```

Investigate DNS resolution, Service endpoints, application health, network connectivity, and Blackbox Exporter configuration.

### 6.3 Investigate Missing Metrics

Check whether backend Pods expose the expected scrape annotations and whether Prometheus discovers them.

```bash
kubectl get pods -n kubeops --show-labels
kubectl describe pods -n kubeops
```

Verify that the backend metrics endpoint is reachable from the monitoring network and that Prometheus targets are healthy.

### 6.4 Investigate Latency Degradation

Inspect the request-duration histogram and compare the 500 ms bucket with the total request count.

Check:

- Backend application logs.
- Pod readiness and restarts.
- CPU and memory utilization.
- HPA status.
- Recent deployment changes.
- Prometheus target availability.

Do not conclude that latency is healthy solely because the latency SLI has no data.

## 7. Monitoring GitOps Adoption

The dedicated Argo CD Application manifest is `infrastructure/argocd/monitoring-app.yaml`.

Its intended configuration is:

| Setting | Value |
|---|---|
| Application | `monitoring-app` |
| Repository | `Zhenyaof/kubeops-platform` |
| Target revision | `main` |
| Source path | `deploy/monitoring` |
| Destination namespace | `monitoring` |

The Application uses these safety options:

```yaml
syncOptions:
  - Prune=false
  - Delete=false
  - FailOnSharedResource=true
```

These settings are intended to prevent automatic pruning or deletion of resources and reject resources already tracked by another Argo CD Application.

### 7.1 Adoption Preflight

Before creating or synchronizing the monitoring Application, run the adoption validator:

```bash
python3 scripts/validate_monitoring_adoption.py
```

The validator checks:

- Existing monitoring resources.
- Deployment and DaemonSet readiness.
- PVC binding and Git-versus-live storage specifications.
- Argo CD resource ownership conflicts.
- Expected new resources.

The validated preflight baseline is:

- 32 existing resources.
- Three planned Blackbox Exporter resources.
- Four existing PVCs.

The four PVCs are:

- `alertmanager-data`
- `grafana-data`
- `loki-data`
- `prometheus-data`

All four must remain Bound, and their storage specifications must remain compatible with the existing claims.

The preflight validator is read-only. It does not create, modify, or delete Kubernetes resources.

### 7.2 Validation Commands

Run these checks before merging or synchronizing:

```bash
python3 scripts/validate_manifests.py
python3 scripts/validate_monitoring_adoption.py
python3 scripts/validate_prometheus_rules.py --mode cluster
python3 -m unittest scripts.tests.test_monitoring_adoption -v
git diff --check
```

Prometheus rules are also validated in CI using `promtool`.

### 7.3 Deployment Procedure

After the feature branch has been reviewed and merged into `main`:

1. Run the monitoring adoption preflight again.
2. Review the Application manifest and its destination.
3. Create the Application:

   ```bash
   kubectl apply -f infrastructure/argocd/monitoring-app.yaml
   ```

4. Inspect the Application status:

   ```bash
   kubectl get application monitoring-app -n argocd
   ```

5. Review the Argo CD resource diff before synchronizing.
6. Synchronize the Application through Argo CD.
7. Verify that existing monitoring resources are adopted.
8. Verify that the three Blackbox Exporter resources become ready.
9. Confirm all four PVCs remain Bound.
10. Verify Prometheus targets, synthetic probe results, and Grafana dashboards.

Do not use broad manual deletion or pruning to resolve adoption problems. Investigate ownership and resource differences first.

## 8. Production Safety

- Review Argo CD diffs before synchronization.
- Preserve existing monitoring PVCs and their data.
- Do not enable pruning or resource deletion as a shortcut.
- Do not modify `redis-lab`.
- Avoid manual changes to Argo CD-managed resources when reconciliation through Argo CD is appropriate.
- Treat missing metrics as unknown until telemetry is restored.
- Do not interpret missing SLI data as successful SLO attainment.

## 9. Implementation Status

The monitoring manifests, adoption validator, SLO rules, dashboard, and validation tooling have been prepared and validated locally.

The local Prometheus rule validation passed:

| Rule file | Rules validated |
|---|---:|
| autoscaling-alerts.yml | 5 |
| node-alerts.yml | 5 |
| slo-alerts.yml | 16 |
| **Total** | **26** |

The adoption validator passed its nine unit tests.

The Blackbox Exporter and dedicated monitoring Application must not be considered deployed until the feature branch is merged and the Argo CD deployment procedure is completed.

Metrics Server deployment and `kubectl top` validation also remain pending.
