def parse_alert(alert, payload):
    if not isinstance(alert, dict):
        raise ValueError("Alert item must be a JSON object.")

    labels = alert.get("labels", {})
    annotations = alert.get("annotations", {})
    common_labels = payload.get("commonLabels", {})
    common_annotations = payload.get("commonAnnotations", {})

    return {
        "labels": labels,
        "annotations": annotations,
        "status": alert.get("status") or payload.get("status", "unknown"),
        "alertname": labels.get("alertname") or common_labels.get("alertname", "UnknownAlert"),
        "severity": labels.get("severity") or common_labels.get("severity", "unknown"),
        "instance": labels.get("instance") or common_labels.get("instance", "unknown"),
        "job": labels.get("job") or common_labels.get("job", "unknown"),
        "environment": labels.get("environment") or common_labels.get("environment", "unknown"),
        "remediation": labels.get("remediation") or common_labels.get("remediation", "manual_review"),
        "summary": annotations.get("summary") or common_annotations.get("summary", "Alert received"),
        "description": annotations.get("description") or common_annotations.get("description", ""),
        "fingerprint": alert.get("fingerprint", "unknown"),
        "starts_at": alert.get("startsAt", ""),
        "ends_at": alert.get("endsAt", ""),
        "generator_url": alert.get("generatorURL") or payload.get("externalURL", ""),
        "receiver": payload.get("receiver", "unknown"),
    }


def parse_alertmanager_payload(payload):
    if not isinstance(payload, dict):
        raise ValueError("Alertmanager payload must be a JSON object.")

    alerts = payload.get("alerts", [])
    if alerts is None:
        return []
    if not isinstance(alerts, list):
        raise ValueError("Alertmanager payload field 'alerts' must be a list.")
    if not alerts:
        return []

    return [parse_alert(alert, payload) for alert in alerts]
