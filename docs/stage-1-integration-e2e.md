# KubeOps Platform — Stage 1: Integration & E2E Verification

**Verification date:** 7 December 2026  
**Repository:** `Zhenyaof/kubeops-platform`  
**Branch:** `main`  
**Latest relevant fix:** `cf8dd12` — `fix(monitoring): correct HPA alert namespace label`

## 1. Stage outcome

**Status: Functionally complete for the KubeOps platform scope.**

The KubeOps backend and monitoring stack are deployed, integrated, and verified through their principal end-to-end paths. Both Argo CD applications report `Synced` and `Healthy`.

This report records observed results. It does not claim that every possible production-readiness, security, disaster-recovery, or load test has been completed; those belong to later project stages.

## 2. GitOps deployment status

The following Argo CD applications were checked with `kubectl get applications -n argocd`:

| Application | Sync status | Health status |
|---|---|---|
| `kubeops-app` | `Synced` | `Healthy` |
| `monitoring-app` | `Synced` | `Healthy` |

The monitoring application tracks the repository's `main` branch and the `deploy/monitoring` path. Its sync safety options include:

```yaml
syncOptions:
  - Prune=false
  - Delete=false
  - FailOnSharedResource=true
```

The HPA alert correction was committed directly to `main` as `cf8dd12`. The updated `prometheus-alert-rules` ConfigMap was selectively synchronized through the `monitoring-app` Application. Prometheus was then restarted because its container arguments did not include `--web.enable-lifecycle`.

## 3. Verified integration results

| Component / path | Observed result |
|---|---|
| FastAPI `/health` | HTTP 200; healthy response |
| FastAPI `/metrics` | Prometheus metrics endpoint returned Python/process metrics and application request counters |
| Prometheus backend scrape | Application series such as `http_requests_total` were successfully queried with the KubeOps backend labels |
| Blackbox Exporter | `probe_success` for the backend `/health` endpoint returned `1` |
| Prometheus alert rules | All 26 rules passed `promtool` validation: 5 autoscaling, 5 node, and 16 SLO rules |
| Grafana | Node overview, autoscaling, and API Reliability & SLO dashboards were opened and checked |
| Loki / Alloy | Loki labels and query-range results were returned; log entries included FastAPI health requests and infrastructure logs |
| Monitoring workloads | Alertmanager, Alloy, Blackbox Exporter, Grafana, kube-state-metrics, Loki, node-exporter, and Prometheus were observed running and ready during validation |
| Monitoring storage | The four existing monitoring PVCs were verified `Bound` and preserved during adoption |
| Argo CD | Both `kubeops-app` and `monitoring-app` were `Synced` and `Healthy` |

### 3.1 Preserved monitoring PVCs

The following pre-existing claims were verified as `Bound` during monitoring adoption:

- `alertmanager-data`
- `grafana-data`
- `loki-data`
- `prometheus-data`

No PVC deletion or replacement was part of the HPA alert correction.

### 3.2 Prometheus rule validation

The cluster-mode rule validation completed successfully:

| Rule file | Rules validated |
|---|---:|
| `autoscaling-alerts.yml` | 5 |
| `node-alerts.yml` | 5 |
| `slo-alerts.yml` | 16 |
| **Total** | **26** |

The validation command was:

```bash
python3 scripts/validate_prometheus_rules.py --mode cluster
```

The result was: `All 3 Prometheus rule files passed promtool validation.`

## 4. HPA missing-metrics alert: root cause and resolution

### 4.1 Symptom

The `KubeopsHPAMetricsMissing` alert was firing even though kube-state-metrics was running and exposing the backend HPA current-replica metric.

The raw Prometheus series had these relevant labels:

```text
kube_horizontalpodautoscaler_status_current_replicas{
  exported_namespace="kubeops",
  horizontalpodautoscaler="kubeops-backend",
  namespace="monitoring",
  job="kubernetes-pods"
}
```

The value observed for the backend HPA metric was `1`.

### 4.2 Root cause

The Prometheus Kubernetes Pod scrape job attaches the scrape target's namespace as the target label `namespace`. Because kube-state-metrics itself runs in the `monitoring` namespace, that target label is `namespace="monitoring"`.

The HPA resource's original namespace is retained on the metric as `exported_namespace="kubeops"`. The old alert expression incorrectly filtered on `namespace="kubeops"`, so it failed to match the metric and produced a false positive.

### 4.3 Fix

Commit `cf8dd12` changed the `KubeopsHPAMetricsMissing` selector from `namespace="kubeops"` to `exported_namespace="kubeops"`:

```promql
absent(kube_horizontalpodautoscaler_status_current_replicas{
  exported_namespace="kubeops",
  horizontalpodautoscaler="kubeops-backend"
})
```

The updated ConfigMap was selectively synchronized through Argo CD. Prometheus was restarted to load the updated rule because lifecycle reload was not enabled in its startup arguments.

### 4.4 Final verification

The following checks were performed:

1. The loaded Prometheus rule API showed the corrected `exported_namespace` selector.
2. The matching HPA metric query returned a series with value `1`.
3. The corrected `absent(...)` expression returned an empty vector (`result: []`).
4. The rule API reported:

```json
{
  "name": "KubeopsHPAMetricsMissing",
  "state": "inactive",
  "health": "ok",
  "alerts": []
}
```

**Resolution:** the false-positive HPA metrics alert is resolved. The HPA itself was not modified.

## 5. Alerts outside the KubeOps project scope

During verification, three `KubernetesPodContainerRestarts` alert series were observed for:

- `redis-0` in namespace `redis-lab`
- `redis-1` in namespace `redis-lab`
- `redis-2` in namespace `redis-lab`

These Redis workloads are outside the KubeOps platform scope. They were deliberately left untouched. Their presence should not be represented as a failure of the KubeOps backend or its monitoring integration.

## 6. Validation commands

The following repository validation commands are part of the documented validation workflow:

```bash
python3 scripts/validate_manifests.py
python3 scripts/validate_monitoring_adoption.py
python3 scripts/validate_prometheus_rules.py --mode cluster
python3 -m unittest scripts.tests.test_monitoring_adoption -v
git diff --check
```

Observed validation results recorded during this work:

- Manifest validation: 18 files and 50 resources checked; passed.
- Monitoring adoption validator: nine unit tests passed.
- Prometheus rule validation: 26 rules passed `promtool` validation.
- The final HPA alert rule correction passed cluster-mode Prometheus rule validation.

## 7. Non-blocking observations for follow-up

The following log observations did not prevent the verified Loki ingestion and query path from working:

- Loki emitted `negative structured metadata bytes received` errors during the observed period.
- Alloy logged a timeout while attempting to send its usage report to Grafana's usage-report endpoint.

These observations are recorded for later review. This report does not assign an unverified root cause to either message.

## 8. Stage 1 completion and next stages

**Stage 1 — Integration & E2E Testing: functionally complete for the KubeOps platform scope.**

The next planned stages are:

1. **Stage 2 — Security Hardening**
2. **Stage 3 — Backup & Disaster Recovery**
3. **Stage 4 — Final Release, documentation, and demonstration**

Completion of Stage 1 does not by itself certify the platform as production-ready. Security hardening, backup/restore validation, and release acceptance remain separate work items.
