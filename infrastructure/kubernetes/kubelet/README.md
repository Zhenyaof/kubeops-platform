# Kubelet Container Log Rotation

## Overview

Kubelet manages container log rotation on Kubernetes nodes. Container logs are collected through the Container Runtime Interface (CRI) and stored under `/var/log/pods/`.

The `/var/log/containers/` directory provides symbolic links to these log files.

## Configuration

The following configuration fragment defines the desired kubelet log rotation settings. These values are intended to be merged into the node's `KubeletConfiguration`:

```yaml
containerLogMaxSize: 50Mi
containerLogMaxFiles: 5
```

| Setting | Value | Description |
|---|---|---|
| containerLogMaxSize | 50Mi | Maximum size of an individual container log file before rotation |
| containerLogMaxFiles | 5 | Maximum number of container log files retained |

## Configuration Scope

These settings apply to container logs managed by kubelet, including application containers and Kubernetes control-plane static Pods.

They do not configure Ubuntu host journald retention.

## Verification

The configuration must be validated and kubelet must successfully reload it before considering the change active.

Useful inspection commands:

```bash
sudo grep -E '^(containerLogMaxSize|containerLogMaxFiles):' \
  /var/lib/kubelet/config.yaml

sudo journalctl -u kubelet -n 50 --no-pager

sudo ls -lah /var/log/pods/
```

## Backup and Recovery

Before modifying the kubelet configuration, preserve a copy of the original file.

If a configuration change causes kubelet startup problems, restore the known-good configuration and investigate the kubelet logs.

Do not commit node-specific credentials, certificates, tokens, or private configuration files to this repository.

## Implementation Status

- [x] Container log rotation settings added to the node configuration
- [ ] Configuration validation
- [ ] Kubelet reload and successful startup verification
- [ ] Log rotation behavior tested
