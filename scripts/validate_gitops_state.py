#!/usr/bin/env python3
"""Read-only runtime validation for KubeOps Argo CD and HPA state."""

import json
import os
import subprocess
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent

APP = os.getenv("ARGOCD_APP", "kubeops-app")
ARGOCD_NS = os.getenv("ARGOCD_NAMESPACE", "argocd")
HPA = os.getenv("HPA_NAME", "kubeops-backend")
HPA_NS = os.getenv("HPA_NAMESPACE", "kubeops")
DEPLOYMENT = os.getenv("BACKEND_DEPLOYMENT", "kubeops-backend")

REPO_URL = "https://github.com/Zhenyaof/kubeops-platform.git"
TARGET_REVISION = "main"
MANIFEST_PATH = "deploy/kubernetes"


class ValidationError(Exception):
    pass


def kubectl_json(*args):
    result = subprocess.run(
        ["kubectl", *args, "-o", "json"],
        cwd=ROOT,
        capture_output=True,
        text=True,
    )
    if result.returncode:
        raise ValidationError(result.stderr.strip())

    return json.loads(result.stdout)


def check(condition, description):
    if not condition:
        raise ValidationError(description)
    print(f"PASS: {description}")


def matches_expected(expected, actual):
    """Check manifest fields while allowing Kubernetes-added defaults."""
    if isinstance(expected, dict):
        return (
            isinstance(actual, dict)
            and all(
                key in actual and matches_expected(value, actual[key])
                for key, value in expected.items()
            )
        )

    if isinstance(expected, list):
        return (
            isinstance(actual, list)
            and len(expected) == len(actual)
            and all(
                matches_expected(left, right)
                for left, right in zip(expected, actual)
            )
        )

    return expected == actual


def main():
    manifest_path = ROOT / "deploy/kubernetes/kubeops-backend-hpa.yaml"
    if not manifest_path.is_file():
        raise ValidationError(f"HPA manifest not found: {manifest_path}")

    manifest = yaml.safe_load(manifest_path.read_text(encoding="utf-8"))
    expected_spec = manifest["spec"]

    application = kubectl_json(
        "get", "application", APP, "-n", ARGOCD_NS
    )
    hpa = kubectl_json("get", "hpa", HPA, "-n", HPA_NS)
    deployment = kubectl_json(
        "get", "deployment", DEPLOYMENT, "-n", HPA_NS
    )

    app_spec = application.get("spec", {})
    app_status = application.get("status", {})
    source = app_spec.get("source", {})

    check(
        app_status.get("sync", {}).get("status") == "Synced",
        "Argo CD Application is Synced",
    )
    check(
        app_status.get("health", {}).get("status") == "Healthy",
        "Argo CD Application is Healthy",
    )
    check(
        source.get("repoURL") == REPO_URL
        and source.get("targetRevision") == TARGET_REVISION
        and source.get("path") == MANIFEST_PATH,
        "Argo CD source points to the expected main branch and manifest path",
    )

    resources = app_status.get("resources", [])
    check(bool(resources), "Argo CD reports managed resources")

    unsynced = [
        f"{r.get('kind')}/{r.get('name')}: {r.get('status')}"
        for r in resources
        if r.get("status") != "Synced"
    ]
    check(not unsynced, "All managed Argo CD resources are Synced")

    expected_tracking = (
        f"{APP}:autoscaling/HorizontalPodAutoscaler:{HPA_NS}/{HPA}"
    )
    tracking = hpa.get("metadata", {}).get("annotations", {}).get(
        "argocd.argoproj.io/tracking-id"
    )
    check(
        tracking == expected_tracking,
        "HPA has the expected Argo CD tracking annotation",
    )

    check(
        matches_expected(expected_spec, hpa.get("spec", {})),
        "Live HPA specification matches the Git manifest",
    )

    conditions = {
        condition.get("type"): condition.get("status")
        for condition in hpa.get("status", {}).get("conditions", [])
    }
    check(
        conditions.get("AbleToScale") == "True"
        and conditions.get("ScalingActive") == "True",
        "HPA is able to scale and has active metrics",
    )

    hpa_status = hpa.get("status", {})
    min_replicas = int(expected_spec.get("minReplicas", 1))
    max_replicas = int(expected_spec["maxReplicas"])
    current = int(hpa_status.get("currentReplicas", 0))
    desired = int(hpa_status.get("desiredReplicas", 0))

    check(
        min_replicas <= current <= max_replicas
        and min_replicas <= desired <= max_replicas,
        "HPA current and desired replicas are within configured limits",
    )

    ready = int(
        deployment.get("status", {}).get("readyReplicas", 0) or 0
    )
    check(ready >= 1, "Backend Deployment has at least one Ready replica")

    print("\nAll GitOps runtime checks passed.")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (ValidationError, KeyError, ValueError, json.JSONDecodeError) as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        sys.exit(1)
