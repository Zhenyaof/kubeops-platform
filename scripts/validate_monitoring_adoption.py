#!/usr/bin/env python3
"""Read-only preflight validation before Argo CD adopts monitoring resources."""

import json
import subprocess
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
MANIFEST_DIR = ROOT / "deploy/monitoring"

CLUSTER_SCOPED = {
    "Namespace",
    "ClusterRole",
    "ClusterRoleBinding",
}


class ValidationError(Exception):
    pass


class ResourceNotFound(ValidationError):
    pass


EXPECTED_CREATE_RESOURCES = {
    ("ConfigMap", "monitoring", "blackbox-exporter-config"),
    ("Deployment", "monitoring", "blackbox-exporter"),
    ("Service", "monitoring", "blackbox-exporter"),
}


def get_live_resource(kind, name, namespace):
    command = ["kubectl", "get", kind, name]

    if namespace:
        command.extend(["-n", namespace])

    command.extend(["-o", "json"])

    result = subprocess.run(
        command,
        cwd=ROOT,
        capture_output=True,
        text=True,
    )

    if result.returncode:
        error = result.stderr.strip()
        if "not found" in error.lower() or "notfound" in error.lower():
            raise ResourceNotFound(error)
        raise ValidationError(error)

    return json.loads(result.stdout)


def validate_readiness(resource):
    kind = resource["kind"]
    name = resource["metadata"]["name"]
    status = resource.get("status", {})
    spec = resource.get("spec", {})

    if kind == "Deployment":
        desired = spec.get("replicas", 1)
        ready = status.get("readyReplicas", 0) or 0

        if ready < desired:
            raise ValidationError(
                f"Deployment ready replicas: {ready}/{desired}"
            )
        return f"ready={ready}/{desired}"

    if kind == "DaemonSet":
        desired = status.get("desiredNumberScheduled", 0)
        ready = status.get("numberReady", 0)

        if ready < desired:
            raise ValidationError(
                f"DaemonSet ready Pods: {ready}/{desired}"
            )
        return f"ready={ready}/{desired}"

    if kind == "PersistentVolumeClaim":
        phase = status.get("phase")

        if phase != "Bound":
            raise ValidationError(f"PVC phase is {phase}, expected Bound")
        return f"phase={phase}"

    if kind == "Namespace":
        phase = status.get("phase")

        if phase != "Active":
            raise ValidationError(
                f"Namespace phase is {phase}, expected Active"
            )
        return f"phase={phase}"

    return "exists"



def get_tracking_configuration():
    config = get_live_resource("configmap", "argocd-cm", "argocd")
    data = config.get("data", {})

    method = data.get(
        "application.resourceTrackingMethod", "annotation"
    ).strip() or "annotation"

    label_key = data.get(
        "application.instanceLabelKey",
        "app.kubernetes.io/instance",
    )

    if method not in {"annotation", "label", "annotation+label"}:
        raise ValidationError(
            f"Unsupported Argo CD resource tracking method: {method}"
        )

    return method, label_key


def validate_tracking_ownership(resource, method, label_key):
    annotations = resource.get("metadata", {}).get("annotations", {})
    labels = resource.get("metadata", {}).get("labels", {})

    if method in {"annotation", "annotation+label"}:
        tracking = annotations.get("argocd.argoproj.io/tracking-id")

        if tracking:
            owner = tracking.split(":", 1)[0]
            if owner != "monitoring-app":
                raise ValidationError(
                    f"Resource is tracked by Argo CD Application: {owner}"
                )

    if method in {"label", "annotation+label"}:
        owner = labels.get(label_key)

        if owner and owner != "monitoring-app":
            raise ValidationError(
                f"Resource has conflicting Argo CD instance label: {owner}"
            )


def validate_pvc_spec(expected, actual):
    expected_spec = expected.get("spec", {})
    actual_spec = actual.get("spec", {})

    expected_class = expected_spec.get("storageClassName")
    actual_class = actual_spec.get("storageClassName")

    if expected_class != actual_class:
        raise ValidationError(
            f"Storage class mismatch: Git={expected_class}, live={actual_class}"
        )

    expected_modes = set(expected_spec.get("accessModes", []))
    actual_modes = set(actual_spec.get("accessModes", []))

    if expected_modes != actual_modes:
        raise ValidationError(
            f"Access mode mismatch: Git={expected_modes}, live={actual_modes}"
        )

    expected_size = (
        expected_spec.get("resources", {})
        .get("requests", {})
        .get("storage")
    )
    actual_size = (
        actual_spec.get("resources", {})
        .get("requests", {})
        .get("storage")
    )

    if expected_size != actual_size:
        raise ValidationError(
            f"Storage capacity mismatch: Git={expected_size}, live={actual_size}"
        )


def main():
    if not MANIFEST_DIR.is_dir():
        raise ValidationError(f"Manifest directory not found: {MANIFEST_DIR}")

    files = sorted(MANIFEST_DIR.glob("*.yaml"))
    if not files:
        raise ValidationError("No YAML manifests found")

    resources = []
    seen = set()

    for path in files:
        for document in yaml.safe_load_all(path.read_text(encoding="utf-8")):
            if document is None:
                continue

            if not isinstance(document, dict):
                raise ValidationError(f"Invalid YAML document in {path}")

            metadata = document.get("metadata", {})
            kind = document.get("kind")
            name = metadata.get("name")
            namespace = metadata.get("namespace")

            if not kind or not name:
                raise ValidationError(
                    f"Missing kind or metadata.name in {path}"
                )

            if kind not in CLUSTER_SCOPED and not namespace:
                raise ValidationError(
                    f"{kind}/{name} has no explicit namespace in {path}"
                )

            identity = (kind, namespace, name)
            if identity in seen:
                raise ValidationError(
                    f"Duplicate manifest resource: {identity}"
                )

            seen.add(identity)
            resources.append((path.name, kind, name, namespace, document))

    tracking_method, label_key = get_tracking_configuration()

    pvc_count = sum(
        1 for _, kind, _, _, _ in resources
        if kind == "PersistentVolumeClaim"
    )

    print(f"Monitoring manifest resources found: {len(resources)}")
    print(f"PVC specifications to verify: {pvc_count}")
    print(f"Argo CD tracking method: {tracking_method}")

    failures = []

    for filename, kind, name, namespace, document in resources:
        location = f"{kind}/{name}"
        if namespace:
            location += f" ({namespace})"

        try:
            live = get_live_resource(kind, name, namespace)
            detail = validate_readiness(live)

            validate_tracking_ownership(
                live, tracking_method, label_key
            )

            if kind == "PersistentVolumeClaim":
                validate_pvc_spec(document, live)
                detail += "; Git PVC spec matches"

            detail += "; no conflicting Argo CD owner"
            print(f"PASS: {location} | {detail}")

        except ResourceNotFound as exc:
            identity = (kind, namespace, name)
            if identity in EXPECTED_CREATE_RESOURCES:
                print(
                    f"PLAN: {location} | new resource; "
                    "Argo CD will create it"
                )
            else:
                failures.append(location)
                print(f"FAIL: {location} | {exc}")

        except (ValidationError, json.JSONDecodeError) as exc:
            failures.append(location)
            print(f"FAIL: {location} | {exc}")

    if failures:
        print(f"\nPreflight failed: {len(failures)} resource(s)")
        return 1

    planned = sum(
        1 for resource in resources
        if (resource[1], resource[3], resource[2])
        in EXPECTED_CREATE_RESOURCES
    )

    print(
        f"\nPreflight passed: {len(resources) - planned} existing "
        f"resources checked; {planned} new resources planned for creation."
    )
    print("No Kubernetes resources were modified.")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (ValidationError, OSError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        sys.exit(1)
