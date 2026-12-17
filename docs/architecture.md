# KubeOps Architecture

## Overview

KubeOps is a Kubernetes operations platform combining a read-only FastAPI management API, GitOps deployment, metrics monitoring, centralized logging, autoscaling, alerting, and disaster recovery.

## System Architecture

```mermaid
flowchart TD
    Git[GitHub Repository] --> Argo[Argo CD]
    Argo --> K8s[Kubernetes Cluster]

    K8s --> API[FastAPI Backend]
    API --> KAPI[Kubernetes API]

    K8s --> Prom[Prometheus]
    K8s --> KSM[kube-state-metrics]
    K8s --> Node[Node Exporter]
    K8s --> Blackbox[Blackbox Exporter]

    K8s --> Alloy[Grafana Alloy]
    Alloy --> Loki[Loki]

    KSM --> Prom
    Node --> Prom
    Blackbox --> Prom
    API --> Prom

    Prom --> Grafana[Grafana]
    Loki --> Grafana
    Prom --> Alert[Alertmanager]

    HPA[Horizontal Pod Autoscaler] --> API

    Backup[Monitoring Backup Automation] --> PVC[Monitoring PVCs]
    PVC --> Restore[Isolated Restore Drill]
    Backup --> Replication[SSH / rsync Replication]
    Replication --> Remote[Remote Backup Server]
```

## Main operational flows



1. **GitOps:** GitHub stores Kubernetes manifests; Argo CD reconciles them into the cluster.



2. **Management API:** FastAPI accesses Kubernetes resources through a dedicated ServiceAccount and least-privilege RBAC.



3. **Metrics:** Prometheus scrapes the backend and infrastructure exporters. Grafana visualizes metrics, while Alertmanager handles alerts.



4. **Autoscaling:** HPA uses resource metrics to scale the FastAPI backend.



5. **Logging:** Grafana Alloy collects container stdout and forwards structured logs to Loki. Grafana supports request-ID queries.



6. **Disaster recovery:** Systemd orchestrates monitoring PVC backups, integrity checks, and SSH/rsync replication to a secondary VMware VM. Isolated PVCs support restore testing.



## Deployment model



Kubernetes manifests are maintained in Git and reconciled by Argo CD. The backend image uses a locally imported containerd image with `imagePullPolicy: Never` in the current lab deployment.



## Recovery limitation



The secondary VMware VM shares the physical host. It provides VM-level redundancy, not independent off-host protection.
