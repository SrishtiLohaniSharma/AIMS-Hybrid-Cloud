import logging
import time

import requests
from requests.auth import HTTPBasicAuth

from aims.config import (
    AIMS_ENABLE_JIRA,
    JIRA_API_TOKEN,
    JIRA_DOMAIN,
    JIRA_EMAIL,
    JIRA_MAX_RETRIES,
    JIRA_PROJECT_KEY,
    JIRA_RETRY_BACKOFF_SECONDS,
    JIRA_RESOLUTION_TRANSITION_NAMES,
    JIRA_TIMEOUT_SECONDS,
)
from aims.logging_utils import log_event


def build_issue_summary(incident):
    classification = incident.get("classification", {})
    priority = classification.get("priority", "P3")
    return f"[{priority}/{incident['severity'].upper()}] {incident['alertname']} on {incident['instance']}"


def build_issue_description(incident):
    lines = [
        "AIMS received an Alertmanager incident.",
        "",
        f"Status: {incident['status']}",
        f"Alert: {incident['alertname']}",
        f"Severity: {incident['severity']}",
        f"Instance: {incident['instance']}",
        f"Job: {incident['job']}",
        f"Environment: {incident['environment']}",
        f"Remediation: {incident['remediation']}",
        f"Fingerprint: {incident['fingerprint']}",
        f"Receiver: {incident['receiver']}",
    ]

    classification = incident.get("classification")
    if classification:
        lines.extend([
            "",
            "Classification:",
            f"Target Type: {classification['target_type']}",
            f"Issue Type: {classification['issue_type']}",
            f"Priority: {classification['priority']}",
            f"Recommended Action: {classification['recommended_action']}",
            f"Automation Safe: {classification['automation_safe']}",
            f"Reason: {classification['reason']}",
        ])

    lifecycle = incident.get("lifecycle")
    if lifecycle:
        lines.extend([
            "",
            "Lifecycle:",
            f"Status: {lifecycle['status']}",
            f"Action: {lifecycle['action']}",
            f"Creates Jira Issue: {lifecycle['create_jira_issue']}",
            f"Runs Remediation: {lifecycle['run_remediation']}",
            f"Message: {lifecycle['message']}",
        ])

    remediation_result = incident.get("remediation_result")
    if remediation_result:
        lines.extend([
            "",
            "Remediation Dispatch:",
            f"Status: {remediation_result['status']}",
            f"Mode: {remediation_result['mode']}",
            f"Action: {remediation_result['action']}",
            f"Handler: {remediation_result['handler']}",
            f"Message: {remediation_result['message']}",
        ])
        if remediation_result.get("playbook"):
            lines.append(f"Playbook: {remediation_result['playbook']}")
        if remediation_result.get("command"):
            lines.append(f"Command: {remediation_result['command']}")
        if remediation_result.get("returncode") is not None:
            lines.append(f"Return Code: {remediation_result['returncode']}")
        if remediation_result.get("target"):
            lines.append(f"Target: {remediation_result['target']}")

    if incident["summary"]:
        lines.extend(["", f"Summary: {incident['summary']}"])
    if incident["description"]:
        lines.append(f"Description: {incident['description']}")
    if incident["starts_at"]:
        lines.extend(["", f"Starts At: {incident['starts_at']}"])
    if incident["ends_at"]:
        lines.append(f"Ends At: {incident['ends_at']}")
    if incident["generator_url"]:
        lines.append(f"Source: {incident['generator_url']}")

    return "\n".join(lines)


def build_remediation_comment(incident):
    remediation_result = incident.get("remediation_result", {})
    lifecycle = incident.get("lifecycle", {})
    classification = incident.get("classification", {})

    lines = [
        "AIMS remediation update",
        "",
        f"Alert: {incident['alertname']}",
        f"Status: {incident['status']}",
        f"Lifecycle Action: {lifecycle.get('action', 'unknown')}",
        f"Priority: {classification.get('priority', 'unknown')}",
        f"Target Type: {classification.get('target_type', 'unknown')}",
        f"Recommended Action: {classification.get('recommended_action', 'unknown')}",
        "",
        "Remediation Result:",
        f"Status: {remediation_result.get('status', 'unknown')}",
        f"Mode: {remediation_result.get('mode', 'unknown')}",
        f"Handler: {remediation_result.get('handler', 'unknown')}",
        f"Message: {remediation_result.get('message', 'unknown')}",
    ]
    if remediation_result.get("playbook"):
        lines.append(f"Playbook: {remediation_result['playbook']}")
    if remediation_result.get("limit"):
        lines.append(f"Limit: {remediation_result['limit']}")
    if remediation_result.get("check_mode") is not None:
        lines.append(f"Check Mode: {remediation_result['check_mode']}")
    if remediation_result.get("command"):
        lines.extend(["", "Command:", remediation_result["command"]])
    if remediation_result.get("returncode") is not None:
        lines.append(f"Return Code: {remediation_result['returncode']}")
    if remediation_result.get("target"):
        lines.append(f"Target: {remediation_result['target']}")
    if remediation_result.get("namespace"):
        lines.append(f"Namespace: {remediation_result['namespace']}")
    if remediation_result.get("workload_kind") and remediation_result.get("workload_name"):
        lines.append(f"Workload: {remediation_result['workload_kind']}/{remediation_result['workload_name']}")
    if remediation_result.get("stderr"):
        lines.extend(["", "stderr:", remediation_result["stderr"][:1500]])
    if remediation_result.get("stdout"):
        lines.extend(["", "stdout:", remediation_result["stdout"][:1500]])

    if incident.get("ends_at"):
        lines.extend(["", f"Resolved At: {incident['ends_at']}"])

    return "\n".join(lines)


def build_resolution_comment(incident):
    lifecycle = incident.get("lifecycle", {})
    state_record = incident.get("state_record", {})

    lines = [
        "AIMS resolution update",
        "",
        f"Alert: {incident['alertname']}",
        f"Status: {incident['status']}",
        f"Lifecycle Action: {lifecycle.get('action', 'unknown')}",
        f"Fingerprint: {incident['fingerprint']}",
        f"Instance: {incident['instance']}",
        f"Resolved At: {state_record.get('resolved_at') or incident.get('ends_at') or 'unknown'}",
        "",
        "The monitoring system reported this alert as resolved. AIMS is closing the incident loop.",
    ]

    if incident.get("generator_url"):
        lines.extend(["", f"Source: {incident['generator_url']}"])

    return "\n".join(lines)


def jira_doc_from_text(text):
    return {
        "type": "doc",
        "version": 1,
        "content": [
            {
                "type": "paragraph",
                "content": [{"type": "text", "text": line or " "}],
            }
            for line in text.splitlines()
        ],
    }


def jira_request(method, url, payload, event_prefix):
    retry_statuses = {429, 500, 502, 503, 504}
    auth = HTTPBasicAuth(JIRA_EMAIL, JIRA_API_TOKEN)
    headers = {
        "Accept": "application/json",
        "Content-Type": "application/json",
    }
    last_error = None

    for attempt in range(1, JIRA_MAX_RETRIES + 1):
        try:
            response = requests.request(
                method,
                url,
                json=payload,
                headers=headers,
                auth=auth,
                timeout=JIRA_TIMEOUT_SECONDS,
            )
            log_event(
                logging.INFO,
                f"{event_prefix}_response",
                attempt=attempt,
                status_code=response.status_code,
                response_body=response.text,
            )

            if response.status_code not in retry_statuses:
                return response

            last_error = f"retryable status code {response.status_code}"
        except requests.RequestException as error:
            last_error = str(error)
            log_event(logging.WARNING, f"{event_prefix}_attempt_failed", attempt=attempt, error=last_error)

        if attempt < JIRA_MAX_RETRIES:
            sleep_seconds = JIRA_RETRY_BACKOFF_SECONDS * attempt
            log_event(logging.INFO, f"{event_prefix}_retry_scheduled", attempt=attempt + 1, sleep_seconds=sleep_seconds)
            time.sleep(sleep_seconds)

    log_event(logging.ERROR, f"{event_prefix}_failed", attempts=JIRA_MAX_RETRIES, error=last_error)
    return None


def jira_is_available():
    if not AIMS_ENABLE_JIRA:
        log_event(logging.INFO, "jira_disabled", required_setting="AIMS_ENABLE_JIRA=true")
        return False

    if not JIRA_DOMAIN or not JIRA_EMAIL or not JIRA_API_TOKEN or JIRA_API_TOKEN == "PASTE_YOUR_TOKEN_HERE":
        log_event(logging.WARNING, "jira_not_configured")
        return False

    return True


def create_jira_issue(summary, description):
    if not jira_is_available():
        return None

    url = f"{JIRA_DOMAIN}/rest/api/3/issue"
    payload = {
        "fields": {
            "project": {"key": JIRA_PROJECT_KEY},
            "summary": summary,
            "description": jira_doc_from_text(description),
            "issuetype": {"name": "Task"},
        }
    }

    log_event(logging.INFO, "jira_create_attempt", jira_url=url, summary=summary)
    return jira_request("POST", url, payload, "jira_create")


def add_jira_comment(issue_key, comment):
    if not issue_key:
        log_event(logging.INFO, "jira_comment_skipped", reason="missing_issue_key")
        return None

    if not jira_is_available():
        return None

    url = f"{JIRA_DOMAIN}/rest/api/3/issue/{issue_key}/comment"
    payload = {"body": jira_doc_from_text(comment)}

    log_event(logging.INFO, "jira_comment_attempt", jira_url=url, issue_key=issue_key)
    return jira_request("POST", url, payload, "jira_comment")


def get_jira_transitions(issue_key):
    if not issue_key:
        log_event(logging.INFO, "jira_transitions_skipped", reason="missing_issue_key")
        return None

    if not jira_is_available():
        return None

    url = f"{JIRA_DOMAIN}/rest/api/3/issue/{issue_key}/transitions"
    log_event(logging.INFO, "jira_transitions_attempt", jira_url=url, issue_key=issue_key)
    response = jira_request("GET", url, None, "jira_transitions")
    if response is None or response.status_code != 200:
        return None

    try:
        return response.json().get("transitions", [])
    except ValueError as error:
        log_event(logging.WARNING, "jira_transitions_invalid_json", issue_key=issue_key, error=str(error))
        return None


def find_resolution_transition(transitions):
    wanted_names = {name.casefold(): name for name in JIRA_RESOLUTION_TRANSITION_NAMES}
    for transition in transitions:
        transition_name = transition.get("name", "")
        if transition_name.casefold() in wanted_names:
            return transition
    return None


def transition_jira_issue(issue_key):
    transitions = get_jira_transitions(issue_key)
    if transitions is None:
        return None

    transition = find_resolution_transition(transitions)
    if not transition:
        log_event(
            logging.WARNING,
            "jira_transition_not_found",
            issue_key=issue_key,
            configured_names=JIRA_RESOLUTION_TRANSITION_NAMES,
            available_names=[item.get("name") for item in transitions],
        )
        return None

    url = f"{JIRA_DOMAIN}/rest/api/3/issue/{issue_key}/transitions"
    payload = {"transition": {"id": transition["id"]}}
    log_event(
        logging.INFO,
        "jira_transition_attempt",
        jira_url=url,
        issue_key=issue_key,
        transition_id=transition["id"],
        transition_name=transition.get("name"),
    )
    return jira_request("POST", url, payload, "jira_transition")


def close_jira_issue_for_resolved_alert(issue_key, incident):
    if not issue_key:
        log_event(logging.INFO, "jira_close_skipped", reason="missing_issue_key")
        return None

    add_jira_comment(issue_key, build_resolution_comment(incident))
    response = transition_jira_issue(issue_key)
    if response is not None and response.status_code == 204:
        log_event(logging.INFO, "jira_close_completed", issue_key=issue_key)
    return response
