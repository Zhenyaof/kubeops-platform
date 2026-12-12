#!/usr/bin/env bash
set -Eeuo pipefail

CONFIG_FILE="${KUBEOPS_REPLICATION_CONFIG:-/etc/kubeops/backup-replication.env}"
BACKUP_ROOT="${KUBEOPS_BACKUP_ROOT:-/mnt/hgfs/KubeOpsBackups}"
SSH_KEY="${KUBEOPS_REPLICATION_SSH_KEY:-/etc/kubeops/ssh/backup_ed25519}"
KNOWN_HOSTS="${KUBEOPS_REPLICATION_KNOWN_HOSTS:-/etc/kubeops/ssh/known_hosts}"

if [[ ! -f "$CONFIG_FILE" ]]; then
    echo "REPLICATION SKIPPED: Remote destination is not configured."
    exit 0
fi

if (( EUID != 0 )); then
    echo "ERROR: Replication must run as root."
    exit 1
fi

if [[ "$(stat -c '%u' "$CONFIG_FILE")" != "0" ]] ||
   [[ -n "$(find "$CONFIG_FILE" -maxdepth 0 -perm /022 -print)" ]]; then
    echo "ERROR: Replication config must be root-owned and not group/world writable."
    exit 1
fi

set -a
source "$CONFIG_FILE"
set +a

REMOTE_HOST="${REMOTE_HOST:-}"
REMOTE_USER="${REMOTE_USER:-}"
REMOTE_DIR="${REMOTE_DIR:-}"
REMOTE_PORT="${REMOTE_PORT:-22}"
REMOTE_RETENTION_DAYS="${REMOTE_RETENTION_DAYS:-30}"

[[ "$REMOTE_HOST" =~ ^[A-Za-z0-9][A-Za-z0-9.-]*$ ]] || {
    echo "ERROR: Invalid REMOTE_HOST."
    exit 1
}

[[ "$REMOTE_USER" =~ ^[A-Za-z0-9._-]+$ ]] || {
    echo "ERROR: Invalid REMOTE_USER."
    exit 1
}

[[ "$REMOTE_DIR" =~ ^/[A-Za-z0-9._/-]+$ ]] &&
[[ "$REMOTE_DIR" != "/" ]] &&
[[ "$REMOTE_DIR" != *"/../"* ]] &&
[[ "$REMOTE_DIR" != */.. ]] &&
[[ "$REMOTE_DIR" != *"/./"* ]] &&
[[ "$REMOTE_DIR" != */. ]] || {
    echo "ERROR: REMOTE_DIR must be a safe absolute path."
    exit 1
}

[[ "$REMOTE_PORT" =~ ^[0-9]+$ ]] &&
(( REMOTE_PORT >= 1 && REMOTE_PORT <= 65535 )) || {
    echo "ERROR: Invalid REMOTE_PORT."
    exit 1
}

[[ "$REMOTE_RETENTION_DAYS" =~ ^[0-9]+$ ]] &&
(( REMOTE_RETENTION_DAYS >= 1 )) || {
    echo "ERROR: Invalid REMOTE_RETENTION_DAYS."
    exit 1
}

REMOTE_DIR="${REMOTE_DIR%/}"

for command in ssh rsync sha256sum realpath mountpoint; do
    command -v "$command" >/dev/null || {
        echo "ERROR: Required command missing: $command"
        exit 1
    }
done

[[ -r "$SSH_KEY" && -r "$KNOWN_HOSTS" ]] || {
    echo "ERROR: SSH identity or verified known_hosts file is missing."
    exit 1
}

[[ "$(stat -c '%u' "$SSH_KEY")" == "0" ]] || {
    echo "ERROR: SSH private key must be root-owned."
    exit 1
}

if ! mountpoint -q /mnt/hgfs; then
    echo "ERROR: VMware backup folder is not mounted."
    exit 1
fi

BACKUP_ROOT="$(realpath -e -- "$BACKUP_ROOT")"

if (( $# > 1 )); then
    echo "Usage: replicate_latest_monitoring_backup.sh [backup-directory]"
    exit 2
fi

if (( $# == 1 )); then
    BACKUP_DIR="$(realpath -e -- "$1")"
else
    mapfile -t CANDIDATES < <(
        find "$BACKUP_ROOT" -mindepth 2 -maxdepth 2 \
            -type f -name SHA256SUMS -printf '%h\n' |
        sort
    )

    BACKUP_DIR=""

    for (( i=${#CANDIDATES[@]}-1; i>=0; i-- )); do
        candidate="${CANDIDATES[$i]}"
        candidate_name="$(basename "$candidate")"

        if [[ "$candidate_name" =~ ^kubeops-monitoring-[0-9]{8}T[0-9]{6}Z$ ]]; then
            BACKUP_DIR="$candidate"
            break
        fi
    done
fi

[[ -n "$BACKUP_DIR" && -d "$BACKUP_DIR" ]] || {
    echo "ERROR: No completed automated backup directory found."
    exit 1
}

[[ "$(dirname "$BACKUP_DIR")" == "$BACKUP_ROOT" ]] || {
    echo "ERROR: Backup directory is outside the configured backup root."
    exit 1
}

BACKUP_NAME="$(basename "$BACKUP_DIR")"

[[ "$BACKUP_NAME" =~ ^kubeops-monitoring-[0-9]{8}T[0-9]{6}Z$ ]] || {
    echo "ERROR: Backup directory name is invalid."
    exit 1
}

[[ -f "$BACKUP_DIR/SHA256SUMS" ]] || {
    echo "ERROR: Backup checksum file is missing."
    exit 1
}

echo "===== VERIFY LOCAL BACKUP ====="
(
    cd "$BACKUP_DIR"
    sha256sum -c SHA256SUMS
)

REMOTE_TARGET="${REMOTE_USER}@${REMOTE_HOST}"
REMOTE_FINAL="${REMOTE_DIR}/${BACKUP_NAME}"
REMOTE_STAGE="${REMOTE_DIR}/.incoming-${BACKUP_NAME}"

SSH_OPTS=(
    -p "$REMOTE_PORT"
    -i "$SSH_KEY"
    -o BatchMode=yes
    -o StrictHostKeyChecking=yes
    -o GlobalKnownHostsFile=/dev/null
    -o "UserKnownHostsFile=$KNOWN_HOSTS"
    -o IdentitiesOnly=yes
    -o ConnectTimeout=15
    -o ServerAliveInterval=30
    -o ServerAliveCountMax=6
)

SSH_COMMAND="ssh -p $REMOTE_PORT -i $SSH_KEY -o BatchMode=yes -o StrictHostKeyChecking=yes -o GlobalKnownHostsFile=/dev/null -o UserKnownHostsFile=$KNOWN_HOSTS -o IdentitiesOnly=yes -o ConnectTimeout=15"

echo "===== CHECK REMOTE DESTINATION ====="

ssh "${SSH_OPTS[@]}" "$REMOTE_TARGET" \
    "command -v rsync >/dev/null 2>&1 && mkdir -p -- '$REMOTE_DIR' && test -w '$REMOTE_DIR'"

if ssh "${SSH_OPTS[@]}" "$REMOTE_TARGET" "test -e '$REMOTE_FINAL'"; then
    echo "Remote backup already exists. Verifying it..."

    ssh "${SSH_OPTS[@]}" "$REMOTE_TARGET" \
        "test -d '$REMOTE_FINAL' && cd '$REMOTE_FINAL' && sha256sum -c SHA256SUMS"

    echo "REMOTE BACKUP ALREADY VERIFIED"
    exit 0
fi

echo "===== PREPARE REMOTE STAGING DIRECTORY ====="

ssh "${SSH_OPTS[@]}" "$REMOTE_TARGET" \
    "rm -rf -- '$REMOTE_STAGE' && mkdir -p -- '$REMOTE_STAGE'"

echo "===== TRANSFER BACKUP OVER SSH ====="

rsync -rt --partial --human-readable --protect-args \
    -e "$SSH_COMMAND" \
    "$BACKUP_DIR/" \
    "${REMOTE_TARGET}:${REMOTE_STAGE}/"

echo "===== VERIFY REMOTE CHECKSUMS ====="

ssh "${SSH_OPTS[@]}" "$REMOTE_TARGET" \
    "cd '$REMOTE_STAGE' &&
     sha256sum -c SHA256SUMS &&
     mv -- '$REMOTE_STAGE' '$REMOTE_FINAL' &&
     cd '$REMOTE_FINAL' &&
     sha256sum -c SHA256SUMS"

echo "===== APPLY REMOTE RETENTION ====="

ssh "${SSH_OPTS[@]}" "$REMOTE_TARGET" \
    "find '$REMOTE_DIR' -mindepth 1 -maxdepth 1 \
     -type d -name 'kubeops-monitoring-*' \
     -mtime +$REMOTE_RETENTION_DAYS \
     -print -exec rm -rf -- {} +"

echo
echo "OFF-HOST REPLICATION SUCCESSFUL"
echo "Backup: $BACKUP_NAME"
echo "Destination: $REMOTE_TARGET:$REMOTE_FINAL"
echo "Remote retention: $REMOTE_RETENTION_DAYS days"
echo "Local backup was preserved."
