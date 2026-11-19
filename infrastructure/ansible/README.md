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
    └── journald/
        ├── defaults/
        │   └── main.yml
        ├── handlers/
        │   └── main.yml
        ├── tasks/
        │   └── main.yml
        └── templates/
            └── journald-retention.conf.j2
```

## Current automation

### Journald configuration

The `journald` role manages persistent systemd-journald retention settings.

| Setting | Value |
|---|---|
| SystemMaxUse | 500M |
| MaxRetentionSec | 14day |
| Configuration file | `/etc/systemd/journald.conf.d/90-kubeops-retention.conf` |
| Owner | root |
| Permissions | 0644 |

The role:
- Ensures the journald configuration directory exists.
- Deploys the retention configuration from a Jinja2 template.
- Restarts `systemd-journald` only when the configuration changes.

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

**Note:** The apply command performs real changes and may restart journald if its configuration changes.

## Validation results

The journald role has passed:

- Ansible inventory validation.
- Local Ansible connectivity test.
- Playbook syntax validation.
- Task listing.
- Check-mode execution with zero changes and zero failures.
- Verification of the deployed configuration, ownership, permissions, and active service state.

The current node already had the desired journald configuration, so the check-mode run confirmed idempotency without requiring a deployment or service restart.

## Scope and limitations

This is a single-node Kubernetes lab environment. The current automation manages journald only; kubelet configuration automation and broader multi-node deployment are separate future tasks.
