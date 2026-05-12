# Prometheus Topology Decision

This document defines how Windows-local Prometheus and Minikube Prometheus should feed AIMS.

## Decision

Use the Windows-local Prometheus and Alertmanager stack as the primary AIMS demo/control-plane path.

```text
Windows Exporter / local targets
  -> Windows-local Prometheus on 127.0.0.1:9090
  -> Windows-local Alertmanager on 127.0.0.1:9094
  -> AIMS listener on 127.0.0.1:5000/webhook
```

Use Minikube Prometheus as a Kubernetes signal source only when Kubernetes-specific demos are needed.

```text
Minikube / Kubernetes metrics
  -> Minikube Prometheus
  -> Minikube Alertmanager or remote alert route
  -> AIMS listener on host-reachable webhook URL
```

## Why This Shape

- The local Windows stack is already wired, validated, and controlled by `scripts/Start_Project.bat`.
- It avoids port conflicts with the Minikube monitoring stack.
- It keeps normal AIMS development independent from Kubernetes cluster availability.
- It lets Kubernetes alerts be added deliberately when the Minikube stack is running.

## Local Stack Responsibilities

The Windows-local stack owns:

- Windows Exporter alerts.
- Local Prometheus health alerts.
- Local Docker/cAdvisor alerts when cAdvisor is exposed to this Prometheus.
- Demo smoke alerts through the `AIMSPipelineSmokeTest` toggle.
- AIMS webhook and Jira flow testing.

Current local ports:

| Service | URL |
| --- | --- |
| AIMS listener | `http://127.0.0.1:5000` |
| Prometheus | `http://127.0.0.1:9090` |
| Alertmanager | `http://127.0.0.1:9094` |
| Windows Exporter | `http://127.0.0.1:9182/metrics` |

## Minikube Stack Responsibilities

The Minikube stack owns:

- Kubernetes pod restart alerts.
- Deployment availability alerts.
- kube-state-metrics alerts.
- Kubernetes-only demo scenarios.

Minikube should send only Kubernetes-relevant alerts to AIMS. Avoid duplicating Windows/local host alerts in Minikube.

## Routing Options

Preferred for local development:

```text
Minikube Alertmanager -> host AIMS webhook
```

This keeps Kubernetes grouping/routing inside the cluster while still using the same Python listener.

Alternative:

```text
Minikube Prometheus -> Windows-local Alertmanager
```

Use this only when the cluster can reliably reach `127.0.0.1:9094` through an explicit host gateway or port-forward. Do not assume `localhost` inside Minikube means the Windows host.

## Label Requirements

All Prometheus sources must use the AIMS alert contract:

- `alertname`
- `severity`
- `instance`
- `job`
- `environment`
- `remediation`

Kubernetes alerts should add:

- `namespace`
- `pod` or `deployment`
- optional `cluster`

Docker alerts should add:

- `container` or `container_name`
- optional `ansible_limit`

## Current Recommendation

For now:

1. Keep Windows-local Prometheus as the active default path.
2. Keep Minikube Prometheus isolated unless testing Kubernetes remediation.
3. When testing Kubernetes, route only Kubernetes alerts into AIMS.
4. Keep `AIMS_REMEDIATION_MODE=dry_run` until labels, grouping, and allowlists are verified.
