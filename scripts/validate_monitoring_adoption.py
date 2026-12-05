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
        raise ValidationError(result.stderr.strip())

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
            resources.append((path.name, kind, name, namespace))

    print(f"Monitoring manifest resources found: {len(resources)}")

    failures = []

    for filename, kind, name, namespace in resources:
        location = f"{kind}/{name}"
        if namespace:
            location += f" ({namespace})"

        try:
            live = get_live_resource(kind, name, namespace)
            detail = validate_readiness(live)
            print(f"PASS: {location} | {detail}")

        except (ValidationError, json.JSONDecodeError) as exc:
            failures.append(location)
            print(f"FAIL: {location} | {exc}")

    if failures:
        print(f"\nPreflight failed: {len(failures)} resource(s)")
        return 1

    print(
        f"\nAll {len(resources)} monitoring resources exist "
        "and passed readiness checks."
    )
    print("No Kubernetes resources were modified.")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (ValidationError, OSError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        sys.exit(1)
