# KubeOps Backup and Disaster Recovery

## 1. Backup Destination

VMware Shared Folder:

- Ubuntu: `/mnt/hgfs/KubeOpsBackups`
- Windows: `C:\KubeOpsBackups`

The shared folder stores backups outside the Ubuntu VM virtual disk.
It remains on the same physical host, so external or remote replication
is still recommended.

## 2. Kubernetes Configuration Backup

A Git bundle and Kubernetes configuration snapshots were created.

Backup location:

`20261211T155031Z`

Included:
- Git repository bundle.
- KubeOps namespace and resources.
- Monitoring resources.
- PersistentVolume and PersistentVolumeClaim definitions.
- Backend RBAC resources.
- Argo CD Application definitions.
- SHA-256 checksums.

## 3. Monitoring Data Backup

Backup location:

`monitoring-pvc-data-20261211T155852Z`

Four monitoring PVCs were backed up:

| Component | PVC | Archive |
|---|---|---|
| Prometheus | prometheus-data | prometheus-data.tar.gz |
| Grafana | grafana-data | grafana-data.tar.gz |
| Loki | loki-data | loki-data.tar.gz |
| Alertmanager | alertmanager-data | alertmanager-data.tar.gz |

The workloads were stopped cleanly before archiving.
Their original replica counts were restored afterward.

## 4. Integrity Verification

SHA-256 verification was successful for all six backup files:
- Four data archives.
- PersistentVolume definitions.
- PersistentVolumeClaim definitions.

Result: 6/6 passed.

## 5. Restore Drill

Each archive was extracted into a temporary directory.

| Component | Restored data |
|---|---:|
| Prometheus | 89 MB |
| Grafana | 1.3 MB |
| Loki | 7.5 MB |
| Alertmanager | 4 KB |

Result: 4/4 archive extraction tests passed.

The original PVCs were not modified during the restore drill.

This validates archive integrity and extraction, but does not yet constitute
a full application restore onto replacement PVCs.

## 6. Recovery Limitations

- Backups are currently stored on the same physical machine as the lab.
- The reusable backup script applies 14-day retention to its own generated backup directories. Automated scheduling remains pending.
- Full application-level recovery testing is pending.
- External or remote backup replication is pending.
- Secret values are intentionally excluded from Git backups.

## 7. Next Steps

1. Implement automated backup scripts.
2. Configure scheduled backups and retention.
3. Test recovery using replacement PVCs.
4. Replicate backups to external or remote storage.
5. Document complete disaster recovery procedures.

## 8. Current Status

Manual Kubernetes configuration and monitoring data backups completed.

SHA-256 integrity checks passed.

All four monitoring data archives passed extraction testing.

Original monitoring PVCs preserved.


## 9. Reusable Backup Tooling

Two reusable scripts are provided:

- `scripts/backup_monitoring.sh`
- `scripts/verify_monitoring_backup.sh`

Run an interactive backup:

```bash
./scripts/backup_monitoring.sh
```

The backup pauses Prometheus, Grafana, Loki, and Alertmanager to create
consistent offline archives. It restores their original replica counts
afterward.

For deliberate non-interactive execution:

```bash
./scripts/backup_monitoring.sh --yes
```

The script retains 14 days of its own generated backup directories.
It does not delete manually created backup directories.

Verify and extraction-test a backup:

```bash
./scripts/verify_monitoring_backup.sh /mnt/hgfs/KubeOpsBackups/BACKUP_DIRECTORY
```

Automated scheduling is intentionally not enabled. Select an acceptable
monitoring maintenance window before configuring a weekly systemd timer
or cron job.

The verification script extracts files into temporary directories. It does
not overwrite or recreate live PVCs.


## Scheduled monitoring backups

A systemd timer runs the monitoring backup daily at 02:30 in the VM's local
timezone, with up to 10 minutes of randomized delay.

The timer invokes scripts/run_scheduled_backup.sh. The wrapper attempts to
mount the VMware shared folder at /mnt/hgfs when necessary, checks the backup
destination, and runs the existing backup script non-interactively.

The service runs as root and uses /home/kuber/.kube/config for Kubernetes
access. The backup script supports root execution without invoking sudo
unnecessarily. The existing 14-day retention policy applies to automated
backup directories.

Install or update the units using the following commands:

    sudo install -o root -g root -m 0644 deploy/systemd/kubeops-monitoring-backup.service /etc/systemd/system/
    sudo install -o root -g root -m 0644 deploy/systemd/kubeops-monitoring-backup.timer /etc/systemd/system/
    sudo systemctl daemon-reload
    sudo systemctl enable --now kubeops-monitoring-backup.timer

Check the next scheduled run with:

    systemctl list-timers kubeops-monitoring-backup.timer

Inspect logs with:

    sudo journalctl -u kubeops-monitoring-backup.service

Persistent=false means missed runs while the VM is powered off are skipped.
Enabling the timer does not launch a backup immediately. A manual service start
does perform a real backup and temporarily stops the four monitoring storage
deployments.

Disable the schedule with:

    sudo systemctl disable --now kubeops-monitoring-backup.timer

## Isolated monitoring PVC restore drill

The restore drill uses a dedicated namespace named
`monitoring-restore-drill`, with four new local-path PVCs matching the sizes
of the original monitoring claims.

Run the drill with:

    ./scripts/run_monitoring_restore_drill.sh

An optional argument can specify another backup directory.

The restore Job mounts the backup directory read-only and extracts the four
archives into the replacement PVCs. It checks that each restored directory
contains files and verifies the Grafana database and Alertmanager state files.

The script records the original monitoring PVC-to-volume mapping and
Deployment replica counts, then compares them after the drill. It does not
scale down or modify the original monitoring Deployments or PVCs.

The test namespace and its PVCs are retained for inspection. To remove only
the isolated test resources after reviewing the results:

    kubectl delete namespace monitoring-restore-drill

This deletes the test PVCs and their local-path volumes. Do not run that
cleanup command until the restore results have been reviewed.

This drill verifies archive extraction and restored file presence on
replacement PVCs. It does not yet verify that each restored dataset can be
opened by a separately launched Prometheus, Grafana, Loki, or Alertmanager
instance.


## Restore drill execution results — December 12, 2026

The isolated restore drill successfully extracted all four monitoring archives into replacement PVCs.

| Component | Files restored | Data size |
|---|---:|---:|
| Prometheus | 69 | 89.0 MB |
| Grafana | 1 | 1.3 MB |
| Loki | 475 | 7.5 MB |
| Alertmanager | 4 | 4.0 KB |

Grafana grafana.db and Alertmanager nflog and silences checks passed.
The restore container exited with code 0. All four replacement PVCs reached Bound, and all four original monitoring PVCs remained Bound.

The initial Job had a 900-second active deadline. Storage provisioning delays caused the Job controller to record DeadlineExceeded before the restore Pod ran successfully. The reusable template now uses a 3600-second active deadline and a 65-minute wait.

This test verifies archive extraction and file presence on replacement PVCs, not application-level startup.
