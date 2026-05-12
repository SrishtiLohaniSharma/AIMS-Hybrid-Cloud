from aims.classification import normalize


def determine_lifecycle_action(incident, existing_record):
    status = normalize(incident["status"])
    has_active_record = bool(existing_record and existing_record.get("status") == "active")

    if status == "firing":
        if has_active_record:
            return {
                "status": "firing",
                "action": "update_existing_incident",
                "create_jira_issue": False,
                "run_remediation": False,
                "state_transition": "active_duplicate",
                "message": "Duplicate firing alert; update existing incident instead of creating a new one.",
            }

        return {
            "status": "firing",
            "action": "open_new_incident",
            "create_jira_issue": True,
            "run_remediation": True,
            "state_transition": "new_active",
            "message": "Alert is active; create/update incident and dispatch remediation.",
        }

    if status == "resolved":
        if has_active_record:
            return {
                "status": "resolved",
                "action": "close_existing_incident",
                "create_jira_issue": False,
                "run_remediation": False,
                "state_transition": "active_to_resolved",
                "message": "Alert has recovered; close/comment the existing incident.",
            }

        return {
            "status": "resolved",
            "action": "ignore_unknown_resolution",
            "create_jira_issue": False,
            "run_remediation": False,
            "state_transition": "resolved_without_active_record",
            "message": "Resolved alert has no active local incident record; no new ticket will be created.",
        }

    return {
        "status": status or "unknown",
        "action": "ignore_unknown_status",
        "create_jira_issue": False,
        "run_remediation": False,
        "state_transition": "ignored",
        "message": "Alert status is unknown; skipping ticket creation and remediation.",
    }
