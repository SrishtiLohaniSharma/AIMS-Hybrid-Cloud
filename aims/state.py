import json
import logging
import os

from aims.config import STATE_DIR, STATE_FILE
from aims.logging_utils import log_event, utc_now


def summarize_remediation_result(result):
    if not result:
        return None

    summary_keys = [
        "status",
        "action",
        "handler",
        "mode",
        "message",
        "playbook",
        "limit",
        "check_mode",
        "command",
        "returncode",
        "target",
        "namespace",
        "workload_kind",
        "workload_name",
        "started_at",
        "finished_at",
    ]
    return {key: result.get(key) for key in summary_keys if key in result}


def load_state():
    if not os.path.exists(STATE_FILE):
        return {"incidents": {}}

    try:
        with open(STATE_FILE, "r", encoding="utf-8") as state_file:
            state = json.load(state_file)
    except (OSError, json.JSONDecodeError) as error:
        log_event(logging.WARNING, "state_load_failed", error=str(error))
        return {"incidents": {}}

    if not isinstance(state, dict):
        return {"incidents": {}}
    state.setdefault("incidents", {})
    return state


def save_state(state):
    os.makedirs(STATE_DIR, exist_ok=True)
    temp_file = f"{STATE_FILE}.tmp"
    try:
        with open(temp_file, "w", encoding="utf-8") as state_file:
            json.dump(state, state_file, indent=2, sort_keys=True)
        os.replace(temp_file, STATE_FILE)
        return True
    except OSError as error:
        log_event(logging.ERROR, "state_save_failed", error=str(error), state_file=STATE_FILE)
        return False


def state_key_for(incident):
    if incident["fingerprint"] and incident["fingerprint"] != "unknown":
        return incident["fingerprint"]

    parts = [
        incident["alertname"],
        incident["instance"],
        incident["job"],
        incident["environment"],
    ]
    return "|".join(parts)


def update_incident_state(state, incident):
    key = incident["state_key"]
    incidents = state.setdefault("incidents", {})
    existing = incidents.get(key, {})
    lifecycle = incident["lifecycle"]

    record = {
        "fingerprint": incident["fingerprint"],
        "alertname": incident["alertname"],
        "instance": incident["instance"],
        "job": incident["job"],
        "environment": incident["environment"],
        "severity": incident["severity"],
        "last_status": incident["status"],
        "last_action": lifecycle["action"],
        "last_seen_at": utc_now(),
        "first_seen_at": existing.get("first_seen_at", utc_now()),
        "starts_at": incident["starts_at"],
        "ends_at": incident["ends_at"],
        "jira_issue_key": existing.get("jira_issue_key"),
        "event_count": existing.get("event_count", 0) + 1,
        "last_remediation_result": summarize_remediation_result(incident.get("remediation_result")),
    }

    if lifecycle["state_transition"] in {"new_active", "active_duplicate"}:
        record["status"] = "active"
        record["resolved_at"] = existing.get("resolved_at")
    elif lifecycle["state_transition"] == "active_to_resolved":
        record["status"] = "resolved"
        record["resolved_at"] = incident["ends_at"] or utc_now()
    else:
        record["status"] = existing.get("status", "ignored")
        record["resolved_at"] = existing.get("resolved_at")

    incidents[key] = record
    return record
