import logging

from flask import Flask, request

from aims.classification import classify_incident
from aims.jira import (
    add_jira_comment,
    build_issue_description,
    build_issue_summary,
    build_remediation_comment,
    close_jira_issue_for_resolved_alert,
    create_jira_issue,
)
from aims.lifecycle import determine_lifecycle_action
from aims.logging_utils import log_event
from aims.parser import parse_alertmanager_payload
from aims.remediation import dispatch_remediation
from aims.state import load_state, save_state, state_key_for, update_incident_state


def create_app():
    app = Flask(__name__)

    @app.route("/health", methods=["GET"])
    def health():
        return {"status": "ok", "service": "aims-listener"}, 200

    @app.route("/webhook", methods=["POST"])
    def alert_listener():
        incoming_data = request.get_json(silent=True)
        if incoming_data is None:
            log_event(logging.WARNING, "webhook_invalid_json", content_type=request.content_type)
            return {"status": "error", "message": "invalid JSON payload"}, 400

        try:
            incidents = parse_alertmanager_payload(incoming_data)
        except ValueError as error:
            log_event(logging.WARNING, "webhook_invalid_payload", error=str(error), payload=incoming_data)
            return {"status": "error", "message": str(error)}, 400

        state = load_state()
        log_event(logging.INFO, "alertmanager_payload_received", alert_count=len(incidents))

        if not incidents:
            log_event(logging.WARNING, "alertmanager_payload_empty", payload=incoming_data)
            return "OK", 200

        failed_alerts = 0
        for incident in incidents:
            try:
                incident["state_key"] = state_key_for(incident)
                existing_record = state["incidents"].get(incident["state_key"])
                incident["classification"] = classify_incident(incident)
                incident["lifecycle"] = determine_lifecycle_action(incident, existing_record)
                incident["remediation_result"] = dispatch_remediation(incident)
                log_event(
                    logging.INFO,
                    "remediation_result_recorded",
                    state_key=incident["state_key"],
                    result=incident["remediation_result"],
                )
                incident["state_record"] = update_incident_state(state, incident)
                log_event(logging.INFO, "incident_parsed", incident=incident)

                if incident["lifecycle"]["create_jira_issue"]:
                    response = create_jira_issue(
                        build_issue_summary(incident),
                        build_issue_description(incident),
                    )
                    if response is not None and response.status_code == 201:
                        issue_key = response.json().get("key")
                        incident["state_record"]["jira_issue_key"] = issue_key
                        state["incidents"][incident["state_key"]] = incident["state_record"]
                        add_jira_comment(issue_key, build_remediation_comment(incident))
                else:
                    log_event(logging.INFO, "jira_create_skipped", reason=incident["lifecycle"]["message"])
                    if incident["lifecycle"]["state_transition"] == "active_to_resolved":
                        close_jira_issue_for_resolved_alert(
                            incident["state_record"].get("jira_issue_key"),
                            incident,
                        )
                    else:
                        add_jira_comment(
                            incident["state_record"].get("jira_issue_key"),
                            build_remediation_comment(incident),
                        )
            except Exception as error:
                failed_alerts += 1
                log_event(
                    logging.ERROR,
                    "incident_processing_failed",
                    error=str(error),
                    incident=incident,
                )

        state_saved = save_state(state)
        if failed_alerts:
            return {
                "status": "partial_failure",
                "processed": len(incidents) - failed_alerts,
                "failed": failed_alerts,
                "state_saved": state_saved,
            }, 207

        return "OK", 200

    return app
