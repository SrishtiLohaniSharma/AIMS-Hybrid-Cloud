import logging
import os
import subprocess
from shutil import which

from aims.config import (
    AIMS_DOCKER_ALLOWED_CONTAINERS,
    AIMS_DOCKER_BIN,
    AIMS_DOCKER_TIMEOUT_SECONDS,
    AIMS_REMEDIATION_MODE,
    BASE_DIR,
)
from aims.logging_utils import log_event, utc_now


def command_to_text(command):
    return subprocess.list2cmdline(command)


def container_from_incident(incident):
    labels = incident.get("labels", {})
    return (
        labels.get("container")
        or labels.get("container_name")
        or labels.get("name")
        or labels.get("container_label_com_docker_compose_service")
        or ""
    ).strip()


def run_docker_container_restart(incident):
    container_name = container_from_incident(incident)
    started_at = utc_now()
    if not container_name:
        return {
            "status": "blocked",
            "message": "Docker remediation requires a container, container_name, or name label.",
            "started_at": started_at,
            "finished_at": utc_now(),
        }

    command = [AIMS_DOCKER_BIN, "restart", container_name]
    command_text = command_to_text(command)

    if AIMS_REMEDIATION_MODE != "active":
        return {
            "status": "dry_run",
            "message": "Docker restart is disabled because AIMS_REMEDIATION_MODE is not active.",
            "target": container_name,
            "command": command_text,
            "started_at": started_at,
            "finished_at": utc_now(),
        }

    if container_name not in AIMS_DOCKER_ALLOWED_CONTAINERS:
        return {
            "status": "blocked",
            "message": "Container is not in AIMS_DOCKER_ALLOWED_CONTAINERS.",
            "target": container_name,
            "command": command_text,
            "started_at": started_at,
            "finished_at": utc_now(),
        }

    if which(AIMS_DOCKER_BIN) is None and not os.path.exists(AIMS_DOCKER_BIN):
        return {
            "status": "failed",
            "message": f"Docker executable not found: {AIMS_DOCKER_BIN}",
            "target": container_name,
            "command": command_text,
            "started_at": started_at,
            "finished_at": utc_now(),
        }

    log_event(logging.INFO, "docker_restart_start", container=container_name, command=command_text)
    try:
        completed = subprocess.run(
            command,
            cwd=BASE_DIR,
            capture_output=True,
            text=True,
            timeout=AIMS_DOCKER_TIMEOUT_SECONDS,
            check=False,
        )
    except subprocess.TimeoutExpired as error:
        finished_at = utc_now()
        log_event(logging.ERROR, "docker_restart_timeout", container=container_name, command=command_text)
        return {
            "status": "timeout",
            "message": f"Docker restart timed out after {AIMS_DOCKER_TIMEOUT_SECONDS} seconds.",
            "target": container_name,
            "command": command_text,
            "stdout": error.stdout or "",
            "stderr": error.stderr or "",
            "started_at": started_at,
            "finished_at": finished_at,
        }

    status = "success" if completed.returncode == 0 else "failed"
    log_event(
        logging.INFO if completed.returncode == 0 else logging.ERROR,
        "docker_restart_finished",
        container=container_name,
        returncode=completed.returncode,
        command=command_text,
    )
    return {
        "status": status,
        "message": "Docker container restart completed." if completed.returncode == 0 else "Docker container restart failed.",
        "target": container_name,
        "command": command_text,
        "returncode": completed.returncode,
        "stdout": completed.stdout,
        "stderr": completed.stderr,
        "started_at": started_at,
        "finished_at": utc_now(),
    }
