# AIMS Alert Payload Contract

This document defines the Alertmanager payload shape and labels that AIMS expects.

Use this as the contract between Prometheus alert rules, Alertmanager routing, the Python listener, Jira ticket creation, and remediation dispatch.

## Contract Version

Current contract: `v1`

This is an internal project contract. If a future code change changes field names or remediation labels, update this document in the same change.

## Webhook Endpoint

Alertmanager sends alerts to:

```text
http://127.0.0.1:5000/webhook
```

The listener expects a JSON body shaped like an Alertmanager webhook payload.

## Alertmanager Grouping Contract

The local Alertmanager config groups alerts around labels that AIMS consumes:

```text
environment, severity, remediation, alertname, instance
```

Specialized routes add target-specific labels such as `container`, `namespace`, `pod`, `deployment`, and `ansible_limit`.

Keep these labels stable in Prometheus rules. Changing them can affect grouping, duplicate detection clarity, Jira descriptions, and remediation routing.

## Required Payload Fields

Top-level fields:

| Field | Required | Used By | Notes |
| --- | --- | --- | --- |
| `receiver` | Recommended | Jira description, state/debugging | Receiver name from Alertmanager. Defaults to `unknown`. |
| `status` | Recommended | Lifecycle fallback | Usually `firing` or `resolved`. Per-alert `status` has priority. |
| `alerts` | Required | Parser | Must be a list. Empty lists are accepted and ignored. |
| `commonLabels` | Optional | Parser fallback | Used when a label is missing on an individual alert. |
| `commonAnnotations` | Optional | Parser fallback | Used when an annotation is missing on an individual alert. |
| `externalURL` | Optional | Jira/source link fallback | Used if an alert has no `generatorURL`. |

Each item in `alerts` must be a JSON object.

## Required Alert Fields

Per-alert fields:

| Field | Required | Used By | Notes |
| --- | --- | --- | --- |
| `status` | Recommended | Lifecycle | `firing` opens/updates incidents. `resolved` closes the local incident and can transition Jira. |
| `labels` | Recommended | Parser/classifier/remediation | Missing labels fall back to `commonLabels` where supported. |
| `annotations` | Recommended | Jira text | Missing annotations fall back to `commonAnnotations`. |
| `fingerprint` | Strongly recommended | Idempotency/state | If missing, AIMS builds a fallback key from alert name, instance, job, and environment. |
| `startsAt` | Recommended | Jira/state | Alert start time. |
| `endsAt` | Recommended for resolved alerts | Jira/state | Alert recovery time. |
| `generatorURL` | Recommended | Jira/source link | Prometheus graph/source URL. |

## Core Labels

These labels are parsed directly by `aims/parser.py`.

| Label | Required | Default | Purpose |
| --- | --- | --- | --- |
| `alertname` | Yes | `UnknownAlert` | Primary classifier input and Jira summary. |
| `severity` | Recommended | `unknown` | Maps to AIMS priority. |
| `instance` | Recommended | `unknown` | Target host, exporter endpoint, EC2 instance ID, or workload target. |
| `job` | Recommended | `unknown` | Prometheus scrape job. Helps distinguish Windows/node/container/k8s alerts. |
| `environment` | Recommended | `unknown` | Environment such as `local`, `dev`, `prod`, `aws`, or `onprem`. |
| `remediation` | Recommended | `manual_review` | Explicit remediation hint. |

## Core Annotations

| Annotation | Required | Default | Purpose |
| --- | --- | --- | --- |
| `summary` | Recommended | `Alert received` | Short Jira-friendly summary. |
| `description` | Recommended | empty string | Longer Jira description. |

## Severity To Priority Mapping

| Severity label | AIMS priority |
| --- | --- |
| `critical`, `page`, `p1` | `P1` |
| `warning`, `high`, `p2` | `P2` |
| anything else | `P3` |
| `test`, `info`, `low`, `p4` | `P4` |

## Lifecycle Semantics

`firing` means Prometheus still sees the condition as active.

AIMS behavior:

- First `firing` event for a fingerprint creates a local active state record.
- If Jira is enabled, AIMS creates one Jira issue for the first firing event.
- AIMS dispatches remediation only for the first firing event.
- Duplicate firing events with the same fingerprint update state but do not repeat remediation.

`resolved` means Prometheus reports that the condition recovered.

AIMS behavior:

- If an active local state record exists, AIMS marks it resolved.
- If Jira issue key exists, AIMS adds a resolution comment and attempts a Jira transition.
- AIMS does not run remediation for resolved alerts.

## Remediation Hint Labels

`remediation` can force or guide the recommended action.

| `remediation` value | Recommended action |
| --- | --- |
| `manual_review` | `manual_review` |
| `none` | classifier default or no-op when matched by smoke test |
| `aws`, `aws_ec2`, `ec2` | `start_or_reboot_ec2` |
| `docker`, `container` | `restart_container` |
| `kubernetes`, `k8s` | `restart_pod_or_rollout_restart` |
| `ansible` | `run_ansible_playbook` |

If `remediation` is any other non-empty value, AIMS treats that value as the recommended action name. Use that carefully; unsupported actions fall back to manual review behavior.

## Automatic Classification Rules

AIMS also classifies alerts from `alertname`, `job`, and `instance`.

| Match | Target type | Issue type | Recommended action |
| --- | --- | --- | --- |
| `alertname` contains `smoke` or `smoketest` | `pipeline` | `smoke_test` | `no_op` |
| `alertname` is `NodeDown` or `InstanceDown`, or contains both `node` and `down` | `host` | `availability` | `restart_or_check_exporter` |
| `alertname` contains `cpu` | `host` or `service` | `high_cpu` | `collect_cpu_diagnostics` |
| `alertname` contains `memory` or `mem` | `host` or `service` | `high_memory` | `collect_memory_diagnostics` |
| `alertname` contains `disk` or `filesystem` | `host` | `disk_pressure` | `clear_temp_or_expand_disk` |
| `alertname` contains `container`, `job` is cAdvisor-like, or remediation says Docker/container | `container` | `container_health` | `restart_container` |
| `alertname` contains `pod`, `job` is Kubernetes-like, or remediation says Kubernetes/k8s | `kubernetes` | `workload_health` | `restart_pod_or_rollout_restart` |
| `alertname` contains `ec2`, `instance` starts with `i-`, or remediation says AWS/EC2 | `aws_ec2` | `cloud_instance_health` | `start_or_reboot_ec2` |

## Ansible-Specific Labels

These labels are consumed by `aims/ansible_runner.py`.

| Label | Purpose |
| --- | --- |
| `ansible_limit` | Overrides the Ansible inventory limit. Example: `local`, `aws_nodes`, `onprem-demo`. |
| `host` | Fallback inventory limit when `ansible_limit` is absent. |
| `ansible_playbook` | Requests an approved playbook by filename. Must be in the wrapper allowlist. |
| `service` | Passed as `aims_service_name`. |
| `service_name` | Fallback for `service`. |
| `process` | Fallback for `service`. |
| `container` | Passed as `aims_container_name`. |
| `container_name` | Fallback for `container`. |
| `name` | Fallback for `container`. |
| `cleanup_paths` | Comma-separated paths passed as `aims_cleanup_paths`. |
| `cleanup_path` | Single-path fallback for `cleanup_paths`. |

Approved playbook filenames:

- `collect_diagnostics.yml`
- `restart_service.yml`
- `cleanup_disk.yml`
- `restart_docker_container.yml`

Approved action-to-playbook mapping:

| Recommended action | Playbook |
| --- | --- |
| `collect_cpu_diagnostics` | `collect_diagnostics.yml` |
| `collect_memory_diagnostics` | `collect_diagnostics.yml` |
| `restart_or_check_exporter` | `restart_service.yml` |
| `clear_temp_or_expand_disk` | `cleanup_disk.yml` |
| `restart_container` | `restart_docker_container.yml` |
| `run_ansible_playbook` | `collect_diagnostics.yml` by default, unless `ansible_playbook` requests another approved file |

## AWS EC2 Labels

For EC2 remediation, use:

| Label | Purpose |
| --- | --- |
| `instance` | Must be the EC2 instance ID, such as `i-0123456789abcdef0`. |
| `remediation` | Use `aws`, `aws_ec2`, or `ec2`. |
| `environment` | Recommended value: `aws` or the environment name. |

Active EC2 remediation still requires `AIMS_REMEDIATION_MODE=active`, AWS credentials, and optional `AIMS_AWS_ALLOWED_INSTANCE_IDS` allowlisting.

## Docker Labels

For Docker container remediation, use:

| Label | Purpose |
| --- | --- |
| `remediation` | Use `docker` or `container`. |
| `container` or `container_name` | Container name to restart. |
| `ansible_limit` | Inventory host or group where Docker is reachable. |

Current behavior routes Docker remediation through the Ansible wrapper and `restart_docker_container.yml`.
Current Docker CLI behavior can also run `docker restart <container>` in active mode when `AIMS_DOCKER_ALLOWED_CONTAINERS` contains the target. In dry-run mode, AIMS only records the command it would run.

## Kubernetes Labels

Kubernetes remediation is classified but not fully implemented yet.
Kubernetes pod and deployment remediation is implemented through `kubectl` and remains dry-run by default.

Supported labels:

| Label | Purpose |
| --- | --- |
| `remediation` | Use `kubernetes` or `k8s`. |
| `namespace` | Kubernetes namespace. |
| `pod` | Pod name when remediating a single pod. |
| `deployment` | Deployment name when doing a rollout restart. |
| `cluster` | Cluster name or context. |

Current behavior:

- `deployment=<name>` maps to `kubectl rollout restart deployment/<name> -n <namespace>`.
- `pod=<name>` maps to `kubectl delete pod <name> -n <namespace>`.
- Active mode requires `AIMS_K8S_ALLOWED_NAMESPACES` and `AIMS_K8S_ALLOWED_WORKLOADS`.

## Demo Smoke Alert

`AIMSPipelineSmokeTest` is available for demonstrations but should stay disabled during normal development.

The toggle files are:

- `configs/smoke_rules.yml`: active file read by Prometheus.
- `configs/smoke_rules.enabled.yml`: contains the always-firing demo alert.
- `configs/smoke_rules.disabled.yml`: contains no alert groups.

Use `scripts/Enable_Smoke_Test.bat` or `scripts/Disable_Smoke_Test.bat`, then restart or reload Prometheus.

The enable script generates a unique `demo_id` label each time. This avoids AIMS idempotency treating repeated demo runs as the same old incident, which is useful when recording a short Jira demo.

Expected AIMS action when enabled:

```text
no_op
```

## Example: CPU Alert

```yaml
- alert: HighCPU
  expr: 100 - (avg by(instance) (rate(windows_cpu_time_total{mode="idle"}[5m])) * 100) > 90
  for: 5m
  labels:
    severity: warning
    environment: local
    remediation: ansible
    ansible_limit: local
  annotations:
    summary: High CPU detected on {{ $labels.instance }}
    description: CPU usage has been above 90 percent for 5 minutes.
```

Expected AIMS action:

```text
collect_cpu_diagnostics -> collect_diagnostics.yml
```

## Example: Disk Alert

```yaml
- alert: DiskPressure
  expr: 100 - ((windows_logical_disk_free_bytes / windows_logical_disk_size_bytes) * 100) > 85
  for: 10m
  labels:
    severity: warning
    environment: local
    remediation: ansible
    ansible_limit: local
    cleanup_paths: /tmp
  annotations:
    summary: Disk pressure on {{ $labels.instance }}
    description: Disk usage crossed the configured threshold.
```

Expected AIMS action:

```text
clear_temp_or_expand_disk -> cleanup_disk.yml
```

## Example: Docker Container Alert

```yaml
- alert: ContainerDown
  expr: absent(container_last_seen{name="api"})
  for: 2m
  labels:
    severity: critical
    environment: local
    remediation: docker
    ansible_limit: docker_hosts
    container: api
  annotations:
    summary: API container is down
    description: cAdvisor has not seen the API container recently.
```

Expected AIMS action:

```text
restart_container -> restart_docker_container.yml
```

## Example: AWS EC2 Alert

```yaml
- alert: EC2InstanceDown
  expr: up{instance="i-0123456789abcdef0"} == 0
  for: 5m
  labels:
    severity: critical
    environment: aws
    remediation: aws_ec2
    instance: i-0123456789abcdef0
  annotations:
    summary: EC2 instance appears down
    description: Prometheus detected the EC2 target as unavailable.
```

Expected AIMS action:

```text
start_or_reboot_ec2
```

## Minimal Alertmanager Webhook Example

```json
{
  "receiver": "web.hook",
  "status": "firing",
  "alerts": [
    {
      "status": "firing",
      "labels": {
        "alertname": "HighCPU",
        "severity": "warning",
        "instance": "localhost:9182",
        "job": "windows",
        "environment": "local",
        "remediation": "ansible",
        "ansible_limit": "local"
      },
      "annotations": {
        "summary": "High CPU detected",
        "description": "CPU is above threshold."
      },
      "startsAt": "2026-05-10T00:00:00Z",
      "fingerprint": "example-high-cpu"
    }
  ],
  "commonLabels": {},
  "commonAnnotations": {},
  "externalURL": "http://127.0.0.1:9090"
}
```

## Validation Checklist

Before adding or changing alert rules:

- Include `alertname`, `severity`, `instance`, `job`, `environment`, and `remediation`.
- Include a stable `fingerprint` through Alertmanager; Prometheus/Alertmanager normally provides this.
- Use `firing` and `resolved` statuses exactly.
- Use `remediation=manual_review` when no safe automation exists.
- Use `AIMS_REMEDIATION_MODE=dry_run` until the rule, labels, and target are verified.
- For Ansible actions, confirm `ansible_limit` maps to a real inventory host or group.
- For Jira closure, confirm the Jira transition name exists or add it to `JIRA_RESOLUTION_TRANSITION_NAMES`.
