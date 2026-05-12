import logging
import os
import subprocess
from shutil import which

from aims.config import (
    AIMS_K8S_ALLOWED_NAMESPACES,
    AIMS_K8S_ALLOWED_WORKLOADS,
    AIMS_KUBECTL_BIN,
    AIMS_KUBECTL_TIMEOUT_SECONDS,
    AIMS_REMEDIATION_MODE,
    BASE_DIR,
)
from aims.logging_utils import log_event, utc_now


def command_to_text(command):
    return subprocess.list2cmdline(command)


def k8s_target_from_incident(incident):
    labels = incident.get("labels", {})
    namespace = (labels.get("namespace") or labels.get("kubernetes_namespace") or "default").strip()
    deployment = (labels.get("deployment") or labels.get("deployment_name") or "").strip()
    pod = (labels.get("pod") or labels.get("pod_name") or "").strip()

    if deployment:
        return namespace, "deployment", deployment
    if pod:
        return namespace, "pod", pod
    return namespace, "", ""


def build_kubectl_command(namespace, workload_kind, workload_name):
    if workload_kind == "deployment":
        return [AIMS_KUBECTL_BIN, "rollout", "restart", f"deployment/{workload_name}", "-n", namespace]
    if workload_kind == "pod":
        return [AIMS_KUBECTL_BIN, "delete", "pod", workload_name, "-n", namespace]
    return []


def workload_key(namespace, workload_kind, workload_name):
    return f"{namespace}/{workload_kind}/{workload_name}"


def run_kubernetes_remediation(incident):
    namespace, workload_kind, workload_name = k8s_target_from_incident(incident)
    started_at = utc_now()
    if not workload_kind or not workload_name:
        return {
            "status": "blocked",
            "message": "Kubernetes remediation requires a deployment or pod label.",
            "namespace": namespace,
            "started_at": started_at,
            "finished_at": utc_now(),
        }

    command = build_kubectl_command(namespace, workload_kind, workload_name)
    command_text = command_to_text(command)
    key = workload_key(namespace, workload_kind, workload_name)

    if AIMS_REMEDIATION_MODE != "active":
        return {
            "status": "dry_run",
            "message": "Kubernetes remediation is disabled because AIMS_REMEDIATION_MODE is not active.",
            "namespace": namespace,
            "workload_kind": workload_kind,
            "workload_name": workload_name,
            "target": key,
            "command": command_text,
            "started_at": started_at,
            "finished_at": utc_now(),
        }

    if namespace not in AIMS_K8S_ALLOWED_NAMESPACES or key not in AIMS_K8S_ALLOWED_WORKLOADS:
        return {
            "status": "blocked",
            "message": "Kubernetes target is not allowed by AIMS_K8S_ALLOWED_NAMESPACES and AIMS_K8S_ALLOWED_WORKLOADS.",
            "namespace": namespace,
            "workload_kind": workload_kind,
            "workload_name": workload_name,
            "target": key,
            "command": command_text,
            "started_at": started_at,
            "finished_at": utc_now(),
        }

    if which(AIMS_KUBECTL_BIN) is None and not os.path.exists(AIMS_KUBECTL_BIN):
        return {
            "status": "failed",
            "message": f"kubectl executable not found: {AIMS_KUBECTL_BIN}",
            "namespace": namespace,
            "workload_kind": workload_kind,
            "workload_name": workload_name,
            "target": key,
            "command": command_text,
            "started_at": started_at,
            "finished_at": utc_now(),
        }

    log_event(logging.INFO, "kubernetes_remediation_start", target=key, command=command_text)
    try:
        completed = subprocess.run(
            command,
            cwd=BASE_DIR,
            capture_output=True,
            text=True,
            timeout=AIMS_KUBECTL_TIMEOUT_SECONDS,
            check=False,
        )
    except subprocess.TimeoutExpired as error:
        finished_at = utc_now()
        log_event(logging.ERROR, "kubernetes_remediation_timeout", target=key, command=command_text)
        return {
            "status": "timeout",
            "message": f"Kubernetes remediation timed out after {AIMS_KUBECTL_TIMEOUT_SECONDS} seconds.",
            "namespace": namespace,
            "workload_kind": workload_kind,
            "workload_name": workload_name,
            "target": key,
            "command": command_text,
            "stdout": error.stdout or "",
            "stderr": error.stderr or "",
            "started_at": started_at,
            "finished_at": finished_at,
        }

    status = "success" if completed.returncode == 0 else "failed"
    log_event(
        logging.INFO if completed.returncode == 0 else logging.ERROR,
        "kubernetes_remediation_finished",
        target=key,
        returncode=completed.returncode,
        command=command_text,
    )
    return {
        "status": status,
        "message": "Kubernetes remediation completed." if completed.returncode == 0 else "Kubernetes remediation failed.",
        "namespace": namespace,
        "workload_kind": workload_kind,
        "workload_name": workload_name,
        "target": key,
        "command": command_text,
        "returncode": completed.returncode,
        "stdout": completed.stdout,
        "stderr": completed.stderr,
        "started_at": started_at,
        "finished_at": utc_now(),
    }
