#!/usr/bin/env python3
"""Extract and validate Prometheus rules embedded in a Kubernetes ConfigMap."""

import argparse
import subprocess
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
MANIFEST = ROOT / "deploy/monitoring/prometheus-alert-rules.yaml"
PROMETHEUS_IMAGE = "prom/prometheus:v3.5.0"


def load_rule_files():
    documents = yaml.safe_load_all(
        MANIFEST.read_text(encoding="utf-8")
    )

    config = next(
        (
            doc for doc in documents
            if isinstance(doc, dict)
            and doc.get("kind") == "ConfigMap"
            and doc.get("metadata", {}).get("name")
            == "prometheus-alert-rules"
        ),
        None,
    )

    if config is None:
        raise ValueError("prometheus-alert-rules ConfigMap not found")

    files = {}

    for filename, content in config.get("data", {}).items():
        if not filename.endswith((".yml", ".yaml")):
            continue

        parsed = yaml.safe_load(content)

        if not isinstance(parsed, dict):
            raise ValueError(f"{filename}: invalid rule document")

        groups = parsed.get("groups")
        if not isinstance(groups, list) or not groups:
            raise ValueError(f"{filename}: missing rule groups")

        for group in groups:
            if not isinstance(group.get("rules"), list):
                raise ValueError(f"{filename}: invalid rules in group")

        files[filename] = content

    if not files:
        raise ValueError("No Prometheus rule files found")

    return files


def validator_command(mode):
    if mode == "cluster":
        return [
            "kubectl", "exec", "-i",
            "-n", "monitoring",
            "deploy/prometheus", "--",
            "promtool", "check", "rules", "/dev/stdin",
        ]

    return [
        "docker", "run", "--rm", "-i",
        "--entrypoint=promtool",
        PROMETHEUS_IMAGE,
        "check", "rules", "/dev/stdin",
    ]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--mode",
        choices=("cluster", "docker"),
        default="docker",
        help="Use the local Prometheus container or pinned Docker image.",
    )
    args = parser.parse_args()

    files = load_rule_files()
    command = validator_command(args.mode)

    total = 0

    for filename, content in sorted(files.items()):
        print(f"Checking {filename}...")

        try:
            result = subprocess.run(
                command,
                input=content,
                capture_output=True,
                text=True,
                cwd=ROOT,
            )
        except FileNotFoundError as exc:
            print(f"ERROR: Required executable not found: {exc.filename}",
                  file=sys.stderr)
            return 1

        if result.stdout:
            print(result.stdout.rstrip())

        if result.stderr:
            print(result.stderr.rstrip(), file=sys.stderr)

        if result.returncode:
            print(f"FAIL: {filename}", file=sys.stderr)
            return result.returncode

        total += 1
        print(f"PASS: {filename}")

    print(f"\nAll {total} Prometheus rule files passed promtool validation.")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, yaml.YAMLError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        sys.exit(1)
