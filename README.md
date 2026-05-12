# AIMS: Automated Incident Management System

AIMS is a local/hybrid-cloud incident automation project. It connects monitoring alerts to a Python "brain" that parses Alertmanager payloads, classifies incidents, tracks alert state, optionally creates or updates Jira records, and dispatches remediation actions in a safe dry-run mode by default.

The current project is designed for controlled demo and development use. It already proves the core Observe -> Detect -> Act wiring locally, while keeping real Jira and AWS actions behind explicit safety switches.

## Current Status

Implemented:

- Prometheus scrape configuration for local Prometheus and Windows Exporter.
- Prometheus alert rules, including `NodeDown` and a disabled-by-default demo `AIMSPipelineSmokeTest`.
- Local Alertmanager routing to the Python webhook.
- Flask webhook listener at `http://127.0.0.1:5000/webhook`.
- Alertmanager payload parsing.
- Alert classification.
- `firing` versus `resolved` lifecycle handling.
- Local idempotency/state tracking by Alertmanager fingerprint.
- Structured JSON application logs.
- Jira issue creation helper, protected by `AIMS_ENABLE_JIRA=true`.
- Jira comment helper for remediation updates.
- Jira transition/closure helper for resolved alerts.
- Dry-run remediation dispatcher.
- AWS EC2 remediation helper integration through `aims/cloud_fixer.py`, protected by `AIMS_REMEDIATION_MODE=active` and optional instance allowlisting.
- Ansible playbook directory, starter playbooks, shared variables, and inventory skeleton.
- Python wrapper for approved `ansible-playbook` execution.
- Remediation result capture in Jira comments and local state.
- Unit tests for parsing, classification, Jira helpers, and remediation dispatch.
- Production-style Prometheus rules for host, container, Kubernetes, and AWS target health signals.
- Docker container restart remediation through the Docker CLI, dry-run by default.
- Kubernetes pod delete and deployment rollout restart remediation through `kubectl`, dry-run by default.

Not fully implemented yet:

- Full test suite.

See `AIMS_BACKLOG.md` for the living implementation backlog.

For the exact Alertmanager label and payload contract, see `docs/alert_contract.md`.

For the Windows-local versus Minikube Prometheus topology decision, see `docs/prometheus_topology.md`.

For credential rotation guidance, see `docs/security_rotation.md`.

For AWS/Grafana hybrid-cloud demo setup, see `docs/aws_grafana_demo.md`.

## Runtime URLs

Use explicit `127.0.0.1` rather than `localhost`, because some Windows tools resolve `localhost` to IPv6 first.

- Listener health: `http://127.0.0.1:5000/health`
- Listener webhook: `http://127.0.0.1:5000/webhook`
- Prometheus UI: `http://127.0.0.1:9090`
- Alertmanager UI: `http://127.0.0.1:9094/#/alerts`
- Grafana UI: `http://127.0.0.1:3000`
- Windows Exporter metrics: `http://127.0.0.1:9182/metrics`

## Project Layout

```text
AIMS Project/
  aims/
    config.py              Environment variables and paths.
    logging_utils.py       Structured JSON logging.
    parser.py              Alertmanager payload parsing.
    classification.py      Incident classification and recommended action selection.
    lifecycle.py           firing/resolved/idempotency lifecycle decisions.
    state.py               Local state file management.
    remediation.py         Dry-run remediation dispatcher.
    ansible_runner.py      Approved ansible-playbook command builder/executor.
    docker_runner.py       Docker restart command builder/executor.
    kubernetes_runner.py   kubectl remediation command builder/executor.
    jira.py                Jira issue and comment helpers.
    cloud_fixer.py         Reusable AWS EC2 helper.
    app.py                 Flask application entrypoint.
    web.py                 Flask routes and request orchestration.
  ansible/
    README.md              Ansible usage, safety notes, and structure.
    inventory/
      hosts.ini            Local, AWS, on-prem, and Docker host groups.
    group_vars/
      all.yml              Shared safe defaults for playbooks.
    playbooks/
      collect_diagnostics.yml
      restart_service.yml
      cleanup_disk.yml
      restart_docker_container.yml
  configs/
    prometheus.yml         Local Prometheus scrape and Alertmanager config.
    node_rules.yml         Prometheus production/local alert rules.
    production_rules.yml   Broader host/container/kubernetes/cloud alert rules.
    smoke_rules.yml        Active smoke-test rule file. Disabled by default.
    smoke_rules.enabled.yml
    smoke_rules.disabled.yml
    alertmanager.yml       Local Alertmanager webhook receiver config.
  data/
    aims_state.json        Local incident state. Ignored by Git.
    prometheus/            Prometheus runtime TSDB data. Ignored by Git.
    alertmanager/          Alertmanager runtime state. Ignored by Git.
  docs/
    alert_contract.md      Alertmanager label/payload contract consumed by AIMS.
    aws_grafana_demo.md    AWS EC2 exporter and Grafana dashboard demo guide.
    prometheus_topology.md Windows-local and Minikube Prometheus routing decision.
    security_rotation.md   Credential rotation and local secret handling guidance.
    screenshots/           Grafana/Jira screenshots and evidence images.
  secrets/
    .env.txt               Local secrets and runtime toggles. Ignored by Git.
    .env.example           Safe template for required variables.
  tools/
    manual/
      test_jira.py         Manual Jira API test helper.
    prometheus-3.11.2.windows-amd64/
      prometheus.exe
      promtool.exe
      LICENSE / NOTICE
    alertmanager-0.32.0.windows-amd64/
      alertmanager.exe
      amtool.exe
      LICENSE / NOTICE
    archives/              Downloaded zip archives.
    legacy-bin/            Older duplicate root-level binaries.
  tests/                   Unit tests for parser/classifier/Jira/remediation behavior.
  scripts/
    Enable_Smoke_Test.bat  Enables the demo pipeline smoke alert.
    Disable_Smoke_Test.bat Disables the demo pipeline smoke alert.
    Reload_Prometheus_Config.bat Reloads Prometheus config after rule toggles.
    Start_Project.bat      Starts listener, Alertmanager, and Prometheus.
  AIMS_BACKLOG.md          Living implementation backlog.
```

## Control Flow

```text
Prometheus
  scrapes metrics from local services such as Windows Exporter
  evaluates alert rules in configs/node_rules.yml
    |
    v
Alertmanager on 127.0.0.1:9094
  groups and routes alerts
  posts webhook payloads to 127.0.0.1:5000/webhook
    |
    v
Python listener
  parses Alertmanager payloads
  classifies each incident
  decides lifecycle action: firing, duplicate firing, resolved, or ignored
  updates data/aims_state.json
  dispatches remediation in dry-run mode by default
  optionally creates Jira issues and comments
```

## Key Safety Switches

All sensitive or mutating behavior is controlled through `secrets/.env.txt`.

```env
AIMS_ENABLE_JIRA=false
AIMS_REMEDIATION_MODE=dry_run
```

Keep these defaults unless you intentionally want real external side effects.

- `AIMS_ENABLE_JIRA=false` means AIMS will not create Jira issues or comments.
- `AIMS_ENABLE_JIRA=true` enables Jira API calls.
- `AIMS_REMEDIATION_MODE=dry_run` means remediation only logs what it would do.
- `AIMS_REMEDIATION_MODE=active` allows implemented remediation helpers to run.

AWS EC2 remediation is additionally protected by:

```env
AWS_REGION=ap-south-1
AWS_EC2_ACTION=start
AIMS_AWS_ALLOWED_INSTANCE_IDS=i-xxxxxxxxxxxxxxxxx
```

If `AIMS_AWS_ALLOWED_INSTANCE_IDS` is set, only listed EC2 instance IDs are allowed.

## Environment Variables

Template: `secrets/.env.example`

Local file: `secrets/.env.txt`

Required for Jira:

```env
JIRA_DOMAIN=https://your-site.atlassian.net
JIRA_EMAIL=your-email@example.com
JIRA_API_TOKEN=your-rotated-api-token
JIRA_PROJECT_KEY=KAN
AIMS_ENABLE_JIRA=false
```

Required for AWS EC2 remediation:

```env
AWS_REGION=ap-south-1
AWS_INSTANCE_ID=i-xxxxxxxxxxxxxxxxx
AWS_EC2_ACTION=start
AIMS_AWS_ALLOWED_INSTANCE_IDS=i-xxxxxxxxxxxxxxxxx
```

Operational settings:

```env
AIMS_REMEDIATION_MODE=dry_run
AIMS_LOG_LEVEL=INFO
AIMS_ANSIBLE_PLAYBOOK_BIN=ansible-playbook
AIMS_ANSIBLE_TIMEOUT_SECONDS=120
AIMS_ANSIBLE_DEFAULT_LIMIT=local
AIMS_DOCKER_BIN=docker
AIMS_DOCKER_TIMEOUT_SECONDS=60
AIMS_DOCKER_ALLOWED_CONTAINERS=api,worker
AIMS_KUBECTL_BIN=kubectl
AIMS_KUBECTL_TIMEOUT_SECONDS=90
AIMS_K8S_ALLOWED_NAMESPACES=default
AIMS_K8S_ALLOWED_WORKLOADS=default/deployment/api,default/pod/api-123
JIRA_TIMEOUT_SECONDS=15
JIRA_MAX_RETRIES=3
JIRA_RETRY_BACKOFF_SECONDS=1.5
JIRA_RESOLUTION_TRANSITION_NAMES=Done,Resolved,Closed
```

## Starting The Local Stack

Run:

```bat
scripts\Start_Project.bat
```

It starts:

- Python listener on `127.0.0.1:5000`
- Alertmanager on `127.0.0.1:9094`
- Prometheus on `127.0.0.1:9090`

Current startup paths:

- Prometheus binary: `tools/prometheus-3.11.2.windows-amd64/prometheus.exe`
- Prometheus config: `configs/prometheus.yml`
- Prometheus data: `data/prometheus`
- Alertmanager binary: `tools/alertmanager-0.32.0.windows-amd64/alertmanager.exe`
- Alertmanager config: `configs/alertmanager.yml`
- Alertmanager data: `data/alertmanager`

## Manual Verification

Check listener:

```powershell
curl.exe -s http://127.0.0.1:5000/health
```

Expected:

```json
{"service":"aims-listener","status":"ok"}
```

Check Prometheus config:

```powershell
.\tools\prometheus-3.11.2.windows-amd64\promtool.exe check config .\configs\prometheus.yml
```

Check production alert rules only:

```powershell
.\tools\prometheus-3.11.2.windows-amd64\promtool.exe check rules .\configs\production_rules.yml
```

Current production rule groups:

- `aims_host_alerts`: high CPU, high memory, disk pressure, Windows Exporter down.
- `aims_container_alerts`: container down, container high CPU.
- `aims_kubernetes_alerts`: pod crash loop, unavailable deployment replicas.
- `aims_cloud_alerts`: AWS-labeled target down.

Cloud rules are intentionally conservative while AWS instances may be stopped. They do not use an `absent()` alert for missing AWS targets.

Check Alertmanager config:

```powershell
.\tools\alertmanager-0.32.0.windows-amd64\amtool.exe check-config .\configs\alertmanager.yml
```

## Alertmanager Routing

Alertmanager sends all alerts to the single AIMS webhook receiver, `aims-webhook`, with `send_resolved: true` so the Python listener receives both `firing` and `resolved` lifecycle events.

Default grouping:

```text
environment, severity, remediation, alertname, instance
```

Specialized routes refine grouping for:

- test/demo alerts
- critical alerts
- Docker/container remediation
- Kubernetes remediation
- AWS/cloud alerts
- Ansible remediation

Critical alerts inhibit warning alerts when `environment`, `alertname`, and `instance` are equal.

Check Prometheus Alertmanager target:

```powershell
curl.exe -s http://127.0.0.1:9090/api/v1/alertmanagers
```

Expected active Alertmanager:

```text
http://127.0.0.1:9094/api/v2/alerts
```

Run unit tests:

```powershell
& 'C:\Users\91991\AppData\Local\Programs\Python\Python312\python.exe' -m unittest discover -s tests -v
```

## Demo Smoke Alert Toggle

`AIMSPipelineSmokeTest` is kept for demonstrations, but it is disabled by default so Alertmanager and Jira are not cluttered with a permanent test alert.

Enable it:

```bat
scripts\Enable_Smoke_Test.bat
```

The enable script generates a fresh `demo_id` label each time. This intentionally changes the Alertmanager fingerprint, so AIMS treats the smoke alert as a new demo incident and can create a Jira ticket when `AIMS_ENABLE_JIRA=true`.

Disable it:

```bat
scripts\Disable_Smoke_Test.bat
```

After changing the toggle, the scripts automatically request a Prometheus reload. If reload fails, run `scripts\Reload_Prometheus_Config.bat` or restart Prometheus. The active file is `configs/smoke_rules.yml`.

## Test Webhook Payload

Use this to test the listener without waiting for a real Prometheus alert:

```powershell
$payload = @{
  receiver = "web.hook"
  status = "firing"
  alerts = @(
    @{
      status = "firing"
      labels = @{
        alertname = "HighCPU"
        severity = "warning"
        instance = "server-01:9182"
        job = "windows"
        environment = "local"
      }
      annotations = @{
        summary = "High CPU test"
        description = "Manual webhook test."
      }
      startsAt = (Get-Date).ToUniversalTime().ToString("o")
      fingerprint = "manual-highcpu-test"
      generatorURL = "http://127.0.0.1:9090/graph"
    }
  )
  externalURL = "http://127.0.0.1:9094"
} | ConvertTo-Json -Depth 8

Invoke-RestMethod -Uri "http://127.0.0.1:5000/webhook" -Method Post -ContentType "application/json" -Body $payload
```

Expected response:

```text
OK
```

Expected behavior:

- A structured log event is emitted.
- `data/aims_state.json` is updated.
- Remediation stays dry-run unless `AIMS_REMEDIATION_MODE=active`.
- Jira is skipped unless `AIMS_ENABLE_JIRA=true`.

## Alert Lifecycle

Alertmanager sends alerts with a status:

- `firing`: the problem is active.
- `resolved`: Prometheus says the condition recovered.

AIMS behavior:

- First `firing` event opens a local incident record and dispatches remediation.
- Duplicate `firing` event with the same fingerprint updates local state but does not create a new Jira issue or repeat remediation.
- `resolved` event closes the local incident state and can comment on the Jira issue when a Jira key exists.

## Local State

State file:

```text
data/aims_state.json
```

It tracks:

- Alert fingerprint.
- Alert name, instance, job, severity, environment.
- First seen and last seen timestamps.
- Event count.
- Active/resolved status.
- Jira issue key when one exists.

This file is runtime data and should not be committed.

## Jira Behavior

Jira calls are disabled unless:

```env
AIMS_ENABLE_JIRA=true
```

When enabled, AIMS can:

- Create Jira issues for new firing alerts.
- Add comments containing remediation output.
- Add resolution comments when Alertmanager sends a resolved alert.
- Transition resolved Jira issues using configured workflow transition names.
- Store the Jira issue key in `data/aims_state.json`.

Resolution transition behavior:

- AIMS reads available transitions from `/rest/api/3/issue/{issueKey}/transitions`.
- It matches against `JIRA_RESOLUTION_TRANSITION_NAMES` in order.
- Default names are `Done`, `Resolved`, and `Closed`.
- If your Jira workflow uses another name, add it to `secrets/.env.txt`.
- If no matching transition exists, AIMS logs the available transition names and leaves the Jira issue unchanged.

## Ansible Remediation Behavior

AIMS has an approved `ansible-playbook` wrapper in `aims/ansible_runner.py`.

Current files:

- `ansible/inventory/hosts.ini`: local, AWS, on-prem, and Docker host groups.
- `ansible/group_vars/all.yml`: shared safe defaults.
- `ansible/playbooks/collect_diagnostics.yml`: collects uptime and disk diagnostics.
- `ansible/playbooks/restart_service.yml`: restarts a named service.
- `ansible/playbooks/cleanup_disk.yml`: removes old temporary files from configured paths.
- `ansible/playbooks/restart_docker_container.yml`: restarts a named Docker container.

Execution behavior:

- In `AIMS_REMEDIATION_MODE=dry_run`, AIMS returns the exact command it would run and adds `--check`.
- In `AIMS_REMEDIATION_MODE=active`, AIMS executes `ansible-playbook`.
- Only playbooks mapped in the wrapper allowlist are allowed.
- Alert labels can override the inventory limit with `ansible_limit`.
- Alert labels can request an approved playbook with `ansible_playbook`.
- Service, container, and cleanup inputs can be passed with labels such as `service`, `container`, or `cleanup_paths`.

Relevant environment variables:

```env
AIMS_ANSIBLE_PLAYBOOK_BIN=ansible-playbook
AIMS_ANSIBLE_TIMEOUT_SECONDS=120
AIMS_ANSIBLE_DEFAULT_LIMIT=local
```

Keep real SSH keys, passwords, and cloud credentials out of inventory files. Use `secrets/.env.txt`, Ansible Vault, or your local SSH agent.

## Remediation Results

Each processed alert gets a structured remediation result with:

- `status`
- `action`
- `handler`
- `mode`
- `message`
- `started_at`
- `finished_at`
- optional Ansible fields such as `playbook`, `limit`, `command`, `returncode`, `stdout`, and `stderr`

The latest compact result is stored in `data/aims_state.json` under `last_remediation_result`. Jira comments include the result details when Jira is enabled.

## Docker Remediation Behavior

Docker alerts are classified when:

- alert name includes `container`, or
- job resembles cAdvisor, or
- remediation label is `docker` or `container`.

Required alert label:

```text
container=api
```

Supported fallbacks are `container_name`, `name`, and `container_label_com_docker_compose_service`.

Default behavior is dry-run. AIMS returns:

```text
docker restart <container>
```

Active Docker remediation requires:

```env
AIMS_REMEDIATION_MODE=active
AIMS_DOCKER_ALLOWED_CONTAINERS=api,worker
```

If the container is not in the allowlist, AIMS blocks the action.

## Kubernetes Remediation Behavior

Kubernetes alerts are classified when:

- alert name includes `pod`, or
- job resembles Kubernetes, or
- remediation label is `kubernetes` or `k8s`.

Supported actions:

- Deployment: `kubectl rollout restart deployment/<deployment> -n <namespace>`
- Pod: `kubectl delete pod <pod> -n <namespace>`

Deployment labels:

```text
namespace=default
deployment=api
```

Pod labels:

```text
namespace=default
pod=api-123
```

Default namespace is `default` when no namespace label is present.

Active Kubernetes remediation requires:

```env
AIMS_REMEDIATION_MODE=active
AIMS_K8S_ALLOWED_NAMESPACES=default
AIMS_K8S_ALLOWED_WORKLOADS=default/deployment/api,default/pod/api-123
```

If the namespace or exact workload key is not allowed, AIMS blocks the action.

## AWS EC2 Remediation Behavior

EC2 alerts are classified when:

- alert name includes `ec2`, or
- instance label starts with `i-`, or
- remediation label is `aws`, `aws_ec2`, or `ec2`.

Recommended action:

```text
start_or_reboot_ec2
```

Default behavior is dry-run:

```text
Would start approved EC2 instance i-... in ap-south-1.
```

Actual AWS calls require:

```env
AIMS_REMEDIATION_MODE=active
AWS_EC2_ACTION=start
AIMS_AWS_ALLOWED_INSTANCE_IDS=i-xxxxxxxxxxxxxxxxx
```

`aims/cloud_fixer.py` uses `boto3` credential resolution. Do not hardcode AWS credentials in source files.

## Logging

AIMS application logs are structured JSON records. Key events include:

- `alertmanager_payload_received`
- `incident_parsed`
- `jira_disabled`
- `jira_create_attempt`
- `jira_create_response`
- `jira_comment_attempt`
- `jira_comment_skipped`
- `jira_transitions_attempt`
- `jira_transition_attempt`
- `jira_transition_not_found`
- `jira_close_completed`
- `remediation_result_recorded`
- `ansible_playbook_start`
- `ansible_playbook_finished`
- `ansible_playbook_timeout`
- `docker_restart_start`
- `docker_restart_finished`
- `docker_restart_timeout`
- `kubernetes_remediation_start`
- `kubernetes_remediation_finished`
- `kubernetes_remediation_timeout`
- `webhook_invalid_json`
- `webhook_invalid_payload`
- `incident_processing_failed`

Flask/Werkzeug also emits development server request logs.

## Troubleshooting

### Alertmanager UI shows no alerts

Check Prometheus alert state:

```powershell
curl.exe -s http://127.0.0.1:9090/api/v1/alerts
```

If no alerts are firing, Alertmanager correctly shows no alert groups.

### `localhost:9094` does not work

Use:

```text
http://127.0.0.1:9094/#/alerts
```

Alertmanager is bound to IPv4 loopback.

### Listener import errors in VS Code

Use the Python interpreter configured in `.vscode/settings.json`:

```text
C:\Users\91991\AppData\Local\Programs\Python\Python312\python.exe
```

Install dependencies if needed:

```powershell
python -m pip install -r requirements.txt
```

### Jira tickets are not created

Check:

```env
AIMS_ENABLE_JIRA=true
JIRA_DOMAIN=...
JIRA_EMAIL=...
JIRA_API_TOKEN=...
JIRA_PROJECT_KEY=...
```

If `AIMS_ENABLE_JIRA=false`, this is expected.

### EC2 remediation does not run

Check:

```env
AIMS_REMEDIATION_MODE=active
AWS_REGION=...
AWS_EC2_ACTION=start
AIMS_AWS_ALLOWED_INSTANCE_IDS=i-...
```

If mode is `dry_run`, this is expected.

### Config validation fails

Validate Prometheus:

```powershell
.\tools\prometheus-3.11.2.windows-amd64\promtool.exe check config .\configs\prometheus.yml
```

Validate Alertmanager:

```powershell
.\tools\alertmanager-0.32.0.windows-amd64\amtool.exe check-config .\configs\alertmanager.yml
```

## Security Notes

- Do not commit `secrets/.env.txt`.
- Keep API tokens and AWS credentials out of Python files.
- Rotate any token that was ever committed, pasted, or exposed.
- Keep `AIMS_ENABLE_JIRA=false` and `AIMS_REMEDIATION_MODE=dry_run` during development unless a real integration test is intentional.
- Use `AIMS_AWS_ALLOWED_INSTANCE_IDS` before enabling active AWS remediation.
