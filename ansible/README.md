# AIMS Ansible Automation

This directory contains the Ansible structure used by AIMS remediation.

The Python listener does not execute these playbooks yet. The next backlog item is the Python wrapper for `ansible-playbook`, which will map classified incidents to these approved playbooks and pass safe variables from the Alertmanager payload.

## Layout

```text
ansible/
  inventory/
    hosts.ini              Development inventory groups and examples.
  group_vars/
    all.yml                Safe default variables shared by playbooks.
  playbooks/
    collect_diagnostics.yml
    restart_service.yml
    cleanup_disk.yml
    restart_docker_container.yml
```

## Inventory Groups

- `local`: the control machine used for local dry-run validation.
- `aws_nodes`: EC2 instances reachable by SSH.
- `onprem_nodes`: on-premise or simulated servers reachable by SSH.
- `docker_hosts`: servers where Docker remediation is allowed.

Replace the placeholder hosts in `inventory/hosts.ini` before active use.

## Safety

Keep remediation conservative:

- Use `--check` while validating new playbooks.
- Limit runs with `--limit <host-or-group>`.
- Keep secrets in `secrets/.env.txt` or Ansible Vault, not in inventory files.
- Add allowlists in Python before executing active remediation.

Example validation command:

```powershell
ansible-playbook -i ansible/inventory/hosts.ini ansible/playbooks/collect_diagnostics.yml --limit local --check
```
