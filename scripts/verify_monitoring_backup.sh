#!/usr/bin/env bash
set -Eeuo pipefail

if [[ $# -ne 1 ]]; then
    echo "Usage: verify_monitoring_backup.sh BACKUP_DIRECTORY"
    exit 2
fi

BACKUP_DIR="$(realpath "$1")"

if [[ ! -f "$BACKUP_DIR/SHA256SUMS" ]]; then
    echo "ERROR: SHA256SUMS not found."
    exit 1
fi

echo "Verifying backup checksums..."
(
    cd "$BACKUP_DIR"
    sha256sum -c SHA256SUMS
)

RESTORE_DIR=$(mktemp -d /tmp/kubeops-restore-test.XXXXXX)
trap 'rm -rf "$RESTORE_DIR"' EXIT

for component in prometheus grafana loki alertmanager; do
    archive="$BACKUP_DIR/${component}-data.tar.gz"

    [[ -f "$archive" ]] || {
        echo "ERROR: Missing archive: $archive"
        exit 1
    }

    echo "Testing extraction: $component"

    mkdir -p "$RESTORE_DIR/$component"

    tar --no-same-owner --no-same-permissions \
        -xzf "$archive" -C "$RESTORE_DIR/$component"

    file_count=$(find "$RESTORE_DIR/$component" -type f | wc -l)

    echo "PASS: $component ($file_count files extracted)"
done

echo
echo "ALL FOUR ARCHIVES PASSED RESTORE EXTRACTION TESTS."
echo "No Kubernetes resources or PVCs were modified."
