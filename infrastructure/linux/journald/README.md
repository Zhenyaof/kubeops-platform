# Ubuntu Journald Retention

## Configuration

The systemd-journald drop-in is defined in `90-kubeops-retention.conf`.

| Setting | Value | Purpose |
|---|---|---|
| SystemMaxUse | 500M | Journal storage limit |
| MaxRetentionSec | 14day | Maximum journal entry age |

## Deployment

Target path:

`/etc/systemd/journald.conf.d/90-kubeops-retention.conf`

Apply changes with:

`sudo systemctl restart systemd-journald`

## Verification

- Configuration file created: PASS
- Journald restarted successfully: PASS
- Service active: PASS
- Effective configuration verified with systemd-analyze: PASS
- Journal usage after restart: 287 MiB

Previous journal usage was approximately 793.7 MiB.

## Scope

This controls Ubuntu system logs, not Kubernetes container logs.

It does not provide centralized log aggregation or long-term archival.
