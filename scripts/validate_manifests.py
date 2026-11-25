#!/usr/bin/env python3

from pathlib import Path
import sys
import yaml

ROOT = Path(__file__).resolve().parent.parent

MANIFEST_DIRS = [
    ROOT / "deploy" / "kubernetes",
    ROOT / "deploy" / "monitoring",
]

errors = []
validated_files = 0
validated_resources = 0
resource_ids = set()


def error(path, message):
    errors.append(f"{path}: {message}")


def validate_resource(path, index, resource):
    global validated_resources

    prefix = f"{path.name} [document {index}]"

    if not isinstance(resource, dict):
        error(prefix, "Kubernetes resource must be a YAML mapping")
        return

    api_version = resource.get("apiVersion")
    kind = resource.get("kind")
    metadata = resource.get("metadata")

    if not isinstance(api_version, str) or not api_version.strip():
        error(prefix, "missing or invalid apiVersion")

    if not isinstance(kind, str) or not kind.strip():
        error(prefix, "missing or invalid kind")

    if not isinstance(metadata, dict):
        error(prefix, "missing or invalid metadata")
        return

    name = metadata.get("name")
    if not isinstance(name, str) or not name.strip():
        error(prefix, "missing or invalid metadata.name")
        return

    if not api_version or not kind:
        return

    identity = (api_version, kind, name, metadata.get("namespace", "default"))

    if identity in resource_ids:
        error(prefix, f"duplicate resource: {kind}/{name}")
    else:
        resource_ids.add(identity)

    validated_resources += 1

    if kind in ("Deployment", "DaemonSet", "StatefulSet"):
        spec = resource.get("spec", {})
        selector = spec.get("selector", {})
        match_labels = selector.get("matchLabels", {})
        template = spec.get("template", {})
        template_metadata = template.get("metadata", {})
        pod_labels = template_metadata.get("labels", {})

        if not isinstance(match_labels, dict) or not match_labels:
            error(prefix, "workload selector.matchLabels must be a non-empty mapping")
        elif not isinstance(pod_labels, dict):
            error(prefix, "pod template metadata.labels must be a mapping")
        elif not all(pod_labels.get(key) == value for key, value in match_labels.items()):
            error(prefix, "workload selector does not match pod template labels")


def main():
    global validated_files

    for directory in MANIFEST_DIRS:
        if not directory.is_dir():
            error(directory, "manifest directory does not exist")
            continue

        for path in sorted(directory.glob("*.yaml")):
            validated_files += 1

            try:
                with path.open(encoding="utf-8") as stream:
                    documents = list(yaml.safe_load_all(stream))

                if not documents or all(document is None for document in documents):
                    error(path.name, "file contains no Kubernetes resources")
                    continue

                for index, resource in enumerate(documents, start=1):
                    if resource is None:
                        continue
                    validate_resource(path, index, resource)

            except (yaml.YAMLError, OSError) as exc:
                error(path.name, f"unable to parse YAML: {exc}")

    print(f"Files scanned: {validated_files}")
    print(f"Resources validated: {validated_resources}")

    if errors:
        print(f"\nValidation failed: {len(errors)} error(s)")
        for item in errors:
            print(f"  ERROR: {item}")
        return 1

    print("\nAll Kubernetes manifests passed validation.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
