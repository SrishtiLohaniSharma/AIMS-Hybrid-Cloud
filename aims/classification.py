def normalize(value):
    return str(value or "").strip().lower()


def classify_incident(incident):
    alertname = normalize(incident["alertname"])
    job = normalize(incident["job"])
    instance = normalize(incident["instance"])
    remediation_hint = normalize(incident["remediation"])
    severity = normalize(incident["severity"])

    classification = {
        "target_type": "unknown",
        "issue_type": "unknown",
        "priority": "P3",
        "recommended_action": "manual_review",
        "automation_safe": False,
        "reason": "No classification rule matched.",
    }

    if severity in {"critical", "page", "p1"}:
        classification["priority"] = "P1"
    elif severity in {"warning", "high", "p2"}:
        classification["priority"] = "P2"
    elif severity in {"test", "info", "low", "p4"}:
        classification["priority"] = "P4"

    if "smoketest" in alertname or "smoke" in alertname:
        classification.update({
            "target_type": "pipeline",
            "issue_type": "smoke_test",
            "priority": "P4",
            "recommended_action": "no_op",
            "automation_safe": True,
            "reason": "Temporary pipeline verification alert.",
        })
    elif "ec2" in alertname or instance.startswith("i-") or "aws" in remediation_hint:
        classification.update({
            "target_type": "aws_ec2",
            "issue_type": "cloud_instance_health",
            "recommended_action": "start_or_reboot_ec2",
            "automation_safe": False,
            "reason": "AWS remediation requires approved instance allowlists.",
        })
    elif alertname in {"nodedown", "instancedown"} or "node" in alertname and "down" in alertname:
        classification.update({
            "target_type": "host",
            "issue_type": "availability",
            "recommended_action": "restart_or_check_exporter",
            "automation_safe": False,
            "reason": "A host or exporter availability alert fired.",
        })
    elif "cpu" in alertname:
        classification.update({
            "target_type": "host" if job in {"windows", "node", "node-exporter"} else "service",
            "issue_type": "high_cpu",
            "recommended_action": "collect_cpu_diagnostics",
            "automation_safe": False,
            "reason": "CPU pressure needs diagnostics before automated remediation.",
        })
    elif "memory" in alertname or "mem" in alertname:
        classification.update({
            "target_type": "host" if job in {"windows", "node", "node-exporter"} else "service",
            "issue_type": "high_memory",
            "recommended_action": "collect_memory_diagnostics",
            "automation_safe": False,
            "reason": "Memory pressure needs diagnostics before automated remediation.",
        })
    elif "disk" in alertname or "filesystem" in alertname:
        classification.update({
            "target_type": "host",
            "issue_type": "disk_pressure",
            "recommended_action": "clear_temp_or_expand_disk",
            "automation_safe": False,
            "reason": "Disk cleanup can be automated after path allowlists are defined.",
        })
    elif "container" in alertname or "cadvisor" in job or "docker" in remediation_hint:
        classification.update({
            "target_type": "container",
            "issue_type": "container_health",
            "recommended_action": "restart_container",
            "automation_safe": False,
            "reason": "Container remediation requires a trusted container identifier.",
        })
    elif "pod" in alertname or "kube" in job or "kubernetes" in remediation_hint:
        classification.update({
            "target_type": "kubernetes",
            "issue_type": "workload_health",
            "recommended_action": "restart_pod_or_rollout_restart",
            "automation_safe": False,
            "reason": "Kubernetes remediation requires namespace and workload labels.",
        })
    remediation_actions = {
        "aws": "start_or_reboot_ec2",
        "aws_ec2": "start_or_reboot_ec2",
        "ec2": "start_or_reboot_ec2",
        "kubernetes": "restart_pod_or_rollout_restart",
        "k8s": "restart_pod_or_rollout_restart",
        "docker": "restart_container",
        "container": "restart_container",
        "ansible": "run_ansible_playbook",
    }

    if remediation_hint in remediation_actions:
        classification["recommended_action"] = remediation_actions[remediation_hint]
        classification["reason"] = "Alert label supplied an explicit remediation hint."
    elif remediation_hint and remediation_hint not in {"manual_review", "none"}:
        classification["recommended_action"] = remediation_hint
        classification["reason"] = "Alert label supplied an explicit remediation hint."

    return classification
