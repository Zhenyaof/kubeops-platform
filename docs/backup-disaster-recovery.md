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
- Automated scheduling and retention are pending.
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
