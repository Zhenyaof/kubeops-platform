# Ansible Infrastructure Automation

This directory contains Ansible automation for managing Linux configuration on Kubernetes nodes.

## Project structure

```text
ansible/
├── ansible.cfg
├── inventory/
│   └── hosts.yml
├── playbooks/
│   └── site.yml
└── roles/
    ├── journald/
    │   ├── defaults/
    │   │   └── main.yml
    │   ├── handlers/
    │   │   └── main.yml
    │   ├── tasks/
    │   │   └── main.yml
    │   └── templates/
    │       └── journald-retention.conf.j2
    └── kubelet/
        ├── defaults/
        │   └── main.yml
        ├── handlers/
        │   └── main.yml
        └── tasks/
            └── main.yml
```

## Current automation

### 1. Kubelet container log rotation

The `kubelet` role manages container log rotation settings in the existing KubeletConfiguration.

| Setting | Value |
|---|---|
| `containerLogMaxSize` | `50Mi` |
| `containerLogMaxFiles` | `5` |
| Configuration file | `/var/lib/kubelet/config.yaml` |
| Owner | `root` |
| Permissions | `0644` |

The role:

- Updates only the two targeted top-level YAML settings.
- Validates the resulting YAML using PyYAML before writing.
- Preserves unrelated kubelet configuration.
- Restarts kubelet only when configuration changes.

### 2. Journald configuration

The `journald` role manages persistent systemd-journald retention settings.

| Setting | Value |
|---|---|
| `SystemMaxUse` | `500M` |
| `MaxRetentionSec` | `14day` |
| Configuration file | `/etc/systemd/journald.conf.d/90-kubeops-retention.conf` |
| Owner | `root` |
| Permissions | `0644` |

The role:

- Ensures the journald configuration directory exists.
- Deploys the retention configuration from a Jinja2 template.
- Restarts `systemd-journald` only when its configuration changes.

## Inventory

The current inventory targets the local Kubernetes node using Ansible's local connection.

## Execution

Run commands from this directory:

```bash
cd infrastructure/ansible
```

Check inventory:

```bash
ansible-inventory --graph
```

Test connectivity:

```bash
ansible kubernetes_nodes -m ping
```

Validate playbook syntax:

```bash
ansible-playbook playbooks/site.yml --syntax-check
```

Inspect available tasks:

```bash
ansible-playbook playbooks/site.yml --list-tasks
```

Simulate changes and inspect the proposed diff:

```bash
ansible-playbook playbooks/site.yml --check --diff --ask-become-pass
```

Apply configuration:

```bash
ansible-playbook playbooks/site.yml --ask-become-pass
```

**Note:** The apply command performs real changes. Journald and kubelet are restarted only when their respective configurations change.

## Validation results

Both roles have passed:

- Ansible inventory validation.
- Local Ansible connectivity test.
- Playbook syntax validation.
- Task listing.
- Check-mode execution with zero changes and zero failures.
- Verification of configuration values, ownership, permissions, and active service states.

The existing node already matched the desired configuration. No service restart was necessary during the Ansible check-mode validation.

## Scope and limitations

This is a single-node Kubernetes lab environment. Current automation manages systemd-journald retention and kubelet container log rotation. Multi-node deployment and additional Linux configuration management are future tasks.

The kubelet role validates YAML syntax using PyYAML; this does not replace Kubernetes-specific configuration schema validation.
