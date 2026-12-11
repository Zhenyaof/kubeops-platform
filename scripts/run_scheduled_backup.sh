#!/usr/bin/env bash
set -Eeuo pipefail

MOUNT_POINT="/mnt/hgfs"
BACKUP_ROOT="${KUBEOPS_BACKUP_ROOT:-/mnt/hgfs/KubeOpsBackups}"
SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"

if ! /usr/bin/mountpoint -q "$MOUNT_POINT"; then
    echo "VMware shared folder is not mounted; attempting mount..."
    /usr/bin/mkdir -p "$MOUNT_POINT"
    /usr/bin/vmhgfs-fuse .host:/ "$MOUNT_POINT" -o allow_other
fi

if ! /usr/bin/mountpoint -q "$MOUNT_POINT"; then
    echo "ERROR: VMware shared folder mount failed."
    exit 1
fi

if [[ ! -d "$BACKUP_ROOT" || ! -w "$BACKUP_ROOT" ]]; then
    echo "ERROR: Backup destination is unavailable: $BACKUP_ROOT"
    exit 1
fi

exec /bin/bash "$SCRIPT_DIR/backup_monitoring.sh" --yes
