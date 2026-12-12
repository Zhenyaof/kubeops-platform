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

## Off-host backup replication

Completed automated monitoring backups can be replicated to a separate Linux
server over SSH using rsync. SSH encrypts the transfer in transit. The remote
server must have SSH access and rsync installed.

Replication is connected to the local backup service using ExecStartPost.
It runs only after the local backup command succeeds. Replication failures are
logged but do not mark a successful local backup as failed and do not delete
the local backup.

The integration is intentionally inactive until a remote configuration file
and verified SSH host key are installed.

### Prepare SSH access

Install rsync and the OpenSSH client on the KubeOps VM. Install rsync and
OpenSSH server on the remote Linux server.

Create a dedicated root-owned SSH identity on the KubeOps VM:

    sudo install -d -o root -g root -m 0700 /etc/kubeops/ssh
    sudo ssh-keygen -t ed25519 -N '' -f /etc/kubeops/ssh/backup_ed25519 -C kubeops-backup-replication
    sudo chmod 0600 /etc/kubeops/ssh/backup_ed25519
    sudo chmod 0644 /etc/kubeops/ssh/backup_ed25519.pub

Add the public key from
`/etc/kubeops/ssh/backup_ed25519.pub` to the dedicated remote user's
`~/.ssh/authorized_keys`.

Obtain the remote SSH host-key fingerprint through a trusted channel and
verify it with the remote administrator before adding the host key:

    sudo ssh-keyscan -p 22 -H backup.example.net | sudo tee -a /etc/kubeops/ssh/known_hosts
    sudo chmod 0600 /etc/kubeops/ssh/known_hosts

Do not trust an unverified ssh-keyscan result by itself.

### Configure the remote destination

Copy the example configuration to the root-only system location and edit
the values for the actual remote host, user, port and absolute directory:

    sudo install -d -o root -g root -m 0700 /etc/kubeops
    sudo install -o root -g root -m 0600 deploy/disaster-recovery/backup-replication.env.example /etc/kubeops/backup-replication.env
    sudoedit /etc/kubeops/backup-replication.env

The replication script validates the host, user, port and remote path before
using them. Keep this configuration root-owned and mode 0600. Do not commit
real server addresses, credentials or private keys to Git.

### Test and enable replication

After installing and verifying the SSH key and remote host key, install rsync
on both systems and test the connection using the configured identity.

Run a manual replication test:

    sudo bash scripts/replicate_latest_monitoring_backup.sh

The script selects the latest completed automated backup, verifies its local
checksums, transfers it into a remote staging directory, verifies the remote
checksums, and then renames it to its final backup directory.

Remote retention removes only old directories matching the
`kubeops-monitoring-*` naming pattern. The default retention is 30 days.
Local backups are not removed by replication.

The backup service invokes replication automatically after a successful
local backup. Update the installed systemd unit after deploying this change:

    sudo install -o root -g root -m 0644 deploy/systemd/kubeops-monitoring-backup.service /etc/systemd/system/kubeops-monitoring-backup.service
    sudo systemctl daemon-reload

A missing remote configuration causes replication to be skipped. A remote
connection or transfer failure is logged and does not invalidate the local
backup.

SSH protects data in transit. At-rest encryption must be provided by the
remote storage system or filesystem if required.
