# AIMS Backlog

This file tracks the known project issues so we can fix them one by one without losing the larger picture.

## In Progress

- [ ] Select the next backlog item.

## Critical Wiring

- [x] Align Alertmanager webhook URL with Flask listener route.
- [x] Avoid port `9093` conflict with Minikube Alertmanager port-forward by running local Alertmanager on `9094`.
- [x] Update Prometheus to send local Windows alerts to local Alertmanager on `127.0.0.1:9094`.
- [x] Fix `scripts/Start_Project.bat` so Prometheus, Alertmanager, and the listener start as separate processes from the correct paths.
- [x] Verify an Alertmanager-style POST reaches the listener and is accepted.
- [x] Verify a real Prometheus alert reaches Alertmanager and creates/attempts a Jira ticket.

## Python Middleware

- [x] Parse Alertmanager payloads into structured incident fields.
- [x] Add alert classification logic.
- [x] Add remediation dispatcher.
- [x] Handle `firing` versus `resolved` alerts.
- [x] Add duplicate/idempotency handling.
- [x] Add persistent state for alert fingerprint -> Jira issue key.
- [x] Replace `print` calls with structured logging.
- [x] Add robust error handling and retries.

## Jira Integration

- [x] Remove hardcoded Jira credentials from source files.
- [x] Rotate exposed Jira token outside this codebase.
- [x] Load Jira config from environment variables or `.env`.
- [x] Add explicit `AIMS_ENABLE_JIRA=true` gate before creating tickets.
- [x] Add richer Jira fields/descriptions.
- [x] Add Jira comments for remediation output.
- [x] Add Jira transition/closure logic.

## Remediation

- [x] Add Ansible playbook directory.
- [x] Add Ansible inventory.
- [x] Add Python wrapper for `ansible-playbook`.
- [x] Add remediation result handling.
- [x] Remove hardcoded AWS credentials from `aims/cloud_fixer.py`.
- [ ] Rotate exposed AWS access key outside this codebase.
- [x] Repair and integrate `aims/cloud_fixer.py` into the listener remediation flow.
- [x] Add Docker container remediation.
- [x] Add Kubernetes pod/deployment remediation.
- [x] Add AWS EC2 remediation using safe credential loading.

## Prometheus And Alerting

- [x] Remove or disable temporary `AIMSPipelineSmokeTest` after pipeline/demo verification is complete.
- [x] Add alert rules for high CPU, high memory, disk pressure, service/process down, container down, pod crashloop, and cloud health.
- [x] Decide how Windows-local Prometheus and Minikube Prometheus should feed AIMS.
- [x] Design Alertmanager grouping/routing by environment, team, severity, and remediation type.
- [x] Document the alert label/payload contract expected by the middleware.

## Project Structure And Quality

- [x] Separate listener source code into focused modules.
- [x] Separate configs, data, binaries, screenshots, and secrets.
- [x] Add `requirements.txt` or `pyproject.toml`.
- [x] Add VS Code interpreter settings for the project Python environment.
- [x] Add tests for parsing, classification, Jira, and remediation dispatch.
- [x] Update README to match actual implementation.
- [x] Resolve Git safe-directory/ownership issue if normal Git workflow is needed.
