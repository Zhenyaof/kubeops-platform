#!/usr/bin/env python3
"""Validate KubeOps autoscaling, monitoring and GitOps configuration."""

import json
import subprocess
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent


def load_docs(path):
    return list(yaml.safe_load_all(path.read_text(encoding="utf-8")))


def find_resource(path, kind, name):
    for doc in load_docs(path):
        if (
            isinstance(doc, dict)
            and doc.get("kind") == kind
            and doc.get("metadata", {}).get("name") == name
        ):
            return doc
    raise ValueError(f"{kind}/{name} not found in {path}")


def validate_hpa():
    path = ROOT / "deploy/kubernetes/kubeops-backend-hpa.yaml"
    hpa = load_docs(path)[0]
    spec = hpa["spec"]

    assert spec["minReplicas"] == 1
    assert spec["maxReplicas"] == 3
    assert spec["scaleTargetRef"]["name"] == "kubeops-backend"

    cpu = next(m for m in spec["metrics"] if m["resource"]["name"] == "cpu")
    assert cpu["resource"]["target"]["averageUtilization"] == 70

    behavior = spec["behavior"]
    up = behavior["scaleUp"]
    down = behavior["scaleDown"]

    assert up["stabilizationWindowSeconds"] == 0
    assert any(
        p["type"] == "Pods" and p["value"] == 1 and p["periodSeconds"] == 30
        for p in up["policies"]
    )
    assert down["stabilizationWindowSeconds"] == 300
    assert any(
        p["type"] == "Pods" and p["value"] == 1 and p["periodSeconds"] == 60
        for p in down["policies"]
    )


def validate_kube_state_metrics():
    path = ROOT / "deploy/monitoring/kube-state-metrics.yaml"
    role = find_resource(path, "ClusterRole", "kube-state-metrics")
    deployment = find_resource(path, "Deployment", "kube-state-metrics")

    permissions = {
        (group, resource)
        for rule in role["rules"]
        for group in rule.get("apiGroups", [])
        for resource in rule.get("resources", [])
        if {"list", "watch"}.issubset(set(rule.get("verbs", [])))
    }

    assert ("apps", "deployments") in permissions
    assert ("autoscaling", "horizontalpodautoscalers") in permissions

    container = next(
        c for c in deployment["spec"]["template"]["spec"]["containers"]
        if c["name"] == "kube-state-metrics"
    )
    resource_arg = next(a for a in container["args"] if a.startswith("--resources="))
    collectors = set(resource_arg.split("=", 1)[1].split(","))

    assert {"pods", "namespaces", "deployments", "horizontalpodautoscalers"} <= collectors


def load_prometheus_groups():
    path = ROOT / "deploy/monitoring/prometheus-alert-rules.yaml"
    config = find_resource(path, "ConfigMap", "prometheus-alert-rules")

    groups = []
    alerts = set()

    for filename, content in config["data"].items():
        if not filename.endswith(".yml"):
            continue

        rules_doc = yaml.safe_load(content)
        assert isinstance(rules_doc.get("groups"), list)

        for group in rules_doc["groups"]:
            assert group.get("name")
            for rule in group.get("rules", []):
                assert rule.get("expr")
                if rule.get("alert"):
                    alerts.add(rule["alert"])
                groups.append(group)

    required = {
        "KubeopsHPAAtMaxReplicas",
        "KubeopsHPAUnableToScale",
        "KubeopsBackendNoAvailableReplicas",
        "KubeopsBackendReplicasUnavailable",
        "KubeopsHPAMetricsMissing",
    }
    assert required <= alerts, f"Missing alerts: {required - alerts}"
    return config, alerts


def validate_prometheus():
    _, alerts = load_prometheus_groups()
    assert len(alerts) >= 10


def load_autoscaling_dashboard():
    path = ROOT / "deploy/monitoring/grafana-dashboard.yaml"
    config = find_resource(path, "ConfigMap", "grafana-node-dashboard")
    dashboard = json.loads(config["data"]["kubeops-autoscaling.json"])

    assert dashboard["uid"] == "kubeops-autoscaling"
    assert len(dashboard["panels"]) >= 5

    panel_ids = set()
    expressions = []

    for panel in dashboard["panels"]:
        assert panel.get("title") and panel.get("targets")
        assert panel["id"] not in panel_ids
        panel_ids.add(panel["id"])

        for target in panel["targets"]:
            assert target.get("expr")
            expressions.append(target["expr"])

    assert len(expressions) >= 11
    return dashboard


def validate_argocd():
    path = ROOT / "infrastructure/argocd/kubeops-app.yaml"
    app = find_resource(path, "Application", "kubeops-app")
    spec = app["spec"]

    rules = spec["ignoreDifferences"]
    assert any(
        r.get("group") == "apps"
        and r.get("kind") == "Deployment"
        and r.get("name") == "kubeops-backend"
        and r.get("namespace") == "kubeops"
        and "/spec/replicas" in r.get("jsonPointers", [])
        for r in rules
    )

    options = spec["syncPolicy"]["syncOptions"]
    assert "RespectIgnoreDifferences=true" in options


def validate_test_script():
    path = ROOT / "scripts/test_hpa_autoscaling.sh"
    subprocess.run(["bash", "-n", str(path)], check=True)


def main():
    checks = [
        ("HPA configuration and scaling policies", validate_hpa),
        ("Kube-state-metrics collectors and RBAC", validate_kube_state_metrics),
        ("Prometheus embedded alert rules", validate_prometheus),
        ("Grafana autoscaling dashboard JSON", load_autoscaling_dashboard),
        ("Argo CD HPA replica protection", validate_argocd),
        ("Autoscaling test Bash syntax", validate_test_script),
    ]

    failures = []

    for name, check in checks:
        try:
            check()
            print(f"PASS: {name}")
        except Exception as exc:
            failures.append(name)
            print(f"FAIL: {name}: {exc}")

    if failures:
        print(f"\nValidation failed: {len(failures)} check(s)")
        return 1

    print(f"\nAll {len(checks)} autoscaling CI checks passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
