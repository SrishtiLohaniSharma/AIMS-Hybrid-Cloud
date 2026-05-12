import json
import logging
import os
import subprocess
from shutil import which

from aims.config import (
    AIMS_ANSIBLE_DEFAULT_LIMIT,
    AIMS_ANSIBLE_PLAYBOOK_BIN,
    AIMS_ANSIBLE_TIMEOUT_SECONDS,
    AIMS_REMEDIATION_MODE,
    ANSIBLE_INVENTORY_FILE,
    ANSIBLE_PLAYBOOK_DIR,
    BASE_DIR,
)
from aims.logging_utils import log_event, utc_now


PLAYBOOK_MAP = {
    "collect_cpu_diagnostics": "collect_diagnostics.yml",
    "collect_memory_diagnostics": "collect_diagnostics.yml",
    "restart_or_check_exporter": "restart_service.yml",
    "clear_temp_or_expand_disk": "cleanup_disk.yml",
    "restart_container": "restart_docker_container.yml",
    "run_ansible_playbook": "collect_diagnostics.yml",
}


def build_command(playbook_name, limit, extra_vars, check_mode):
    playbook_path = os.path.join(ANSIBLE_PLAYBOOK_DIR, playbook_name)
    command = [
        AIMS_ANSIBLE_PLAYBOOK_BIN,
        "-i",
        ANSIBLE_INVENTORY_FILE,
        playbook_path,
        "--limit",
        limit,
        "--extra-vars",
        json.dumps(extra_vars, sort_keys=True),
    ]
    if check_mode:
        command.append("--check")
    return command


def command_to_text(command):
    return subprocess.list2cmdline(command)


def resolve_playbook(action, incident):
    labels = incident.get("labels", {})
    requested_playbook = labels.get("ansible_playbook", "").strip()
    if requested_playbook:
        requested_playbook = os.path.basename(requested_playbook)
        if requested_playbook not in set(PLAYBOOK_MAP.values()):
            return None, f"Requested playbook '{requested_playbook}' is not in the approved playbook allowlist."
        return requested_playbook, None

    return PLAYBOOK_MAP.get(action), None


def resolve_limit(incident):
    labels = incident.get("labels", {})
    return labels.get("ansible_limit") or labels.get("host") or AIMS_ANSIBLE_DEFAULT_LIMIT


def resolve_extra_vars(incident, action):
    labels = incident.get("labels", {})
    extra_vars = {
        "aims_alertname": incident["alertname"],
        "aims_instance": incident["instance"],
        "aims_job": incident["job"],
        "aims_environment": incident["environment"],
        "aims_severity": incident["severity"],
        "aims_fingerprint": incident["fingerprint"],
    }

    service_name = labels.get("service") or labels.get("service_name") or labels.get("process")
    container_name = labels.get("container") or labels.get("container_name") or labels.get("name")
    cleanup_paths = labels.get("cleanup_paths") or labels.get("cleanup_path")

    if service_name:
        extra_vars["aims_service_name"] = service_name
    if container_name:
        extra_vars["aims_container_name"] = container_name
    if cleanup_paths:
        extra_vars["aims_cleanup_paths"] = [item.strip() for item in cleanup_paths.split(",") if item.strip()]

    if action == "restart_or_check_exporter" and "aims_service_name" not in extra_vars:
        extra_vars["aims_service_name"] = "windows_exporter" if incident["job"] == "windows" else "node_exporter"

    return extra_vars


def run_ansible_playbook(action, incident):
    playbook_name, error = resolve_playbook(action, incident)
    if error:
        return {
            "status": "blocked",
            "message": error,
            "started_at": utc_now(),
            "finished_at": utc_now(),
        }
    if not playbook_name:
        return {
            "status": "skipped",
            "message": f"No Ansible playbook is mapped for action '{action}'.",
            "started_at": utc_now(),
            "finished_at": utc_now(),
        }

    playbook_path = os.path.join(ANSIBLE_PLAYBOOK_DIR, playbook_name)
    if not os.path.exists(playbook_path):
        now = utc_now()
        return {
            "status": "failed",
            "message": f"Mapped playbook does not exist: {playbook_path}",
            "playbook": playbook_name,
            "started_at": now,
            "finished_at": now,
        }

    limit = resolve_limit(incident)
    extra_vars = resolve_extra_vars(incident, action)
    check_mode = AIMS_REMEDIATION_MODE != "active"
    command = build_command(playbook_name, limit, extra_vars, check_mode)
    command_text = command_to_text(command)

    if AIMS_REMEDIATION_MODE != "active":
        now = utc_now()
        return {
            "status": "dry_run",
            "message": "Ansible execution is disabled because AIMS_REMEDIATION_MODE is not active.",
            "playbook": playbook_name,
            "limit": limit,
            "check_mode": check_mode,
            "command": command_text,
            "started_at": now,
            "finished_at": now,
        }

    if which(AIMS_ANSIBLE_PLAYBOOK_BIN) is None and not os.path.exists(AIMS_ANSIBLE_PLAYBOOK_BIN):
        now = utc_now()
        return {
            "status": "failed",
            "message": f"Ansible executable not found: {AIMS_ANSIBLE_PLAYBOOK_BIN}",
            "playbook": playbook_name,
            "limit": limit,
            "check_mode": check_mode,
            "command": command_text,
            "started_at": now,
            "finished_at": now,
        }

    started_at = utc_now()
    log_event(logging.INFO, "ansible_playbook_start", action=action, command=command_text)
    try:
        completed = subprocess.run(
            command,
            cwd=BASE_DIR,
            capture_output=True,
            text=True,
            timeout=AIMS_ANSIBLE_TIMEOUT_SECONDS,
            check=False,
        )
    except subprocess.TimeoutExpired as error:
        finished_at = utc_now()
        log_event(logging.ERROR, "ansible_playbook_timeout", action=action, command=command_text)
        return {
            "status": "timeout",
            "message": f"Ansible playbook timed out after {AIMS_ANSIBLE_TIMEOUT_SECONDS} seconds.",
            "playbook": playbook_name,
            "limit": limit,
            "check_mode": check_mode,
            "command": command_text,
            "stdout": error.stdout or "",
            "stderr": error.stderr or "",
            "started_at": started_at,
            "finished_at": finished_at,
        }

    finished_at = utc_now()
    status = "success" if completed.returncode == 0 else "failed"
    log_event(
        logging.INFO if completed.returncode == 0 else logging.ERROR,
        "ansible_playbook_finished",
        action=action,
        returncode=completed.returncode,
        command=command_text,
    )
    return {
        "status": status,
        "message": "Ansible playbook completed." if completed.returncode == 0 else "Ansible playbook failed.",
        "playbook": playbook_name,
        "limit": limit,
        "check_mode": check_mode,
        "command": command_text,
        "returncode": completed.returncode,
        "stdout": completed.stdout,
        "stderr": completed.stderr,
        "started_at": started_at,
        "finished_at": finished_at,
    }
