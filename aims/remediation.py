from aims.ansible_runner import run_ansible_playbook
from aims.cloud_fixer import remediate_ec2_instance
from aims.config import (
    AIMS_AWS_ALLOWED_INSTANCE_IDS,
    AIMS_REMEDIATION_MODE,
    AWS_EC2_ACTION,
    AWS_REGION,
)
from aims.docker_runner import run_docker_container_restart
from aims.kubernetes_runner import run_kubernetes_remediation
from aims.logging_utils import utc_now


def build_remediation_result(status, action, handler, message, **details):
    result = {
        "status": status,
        "action": action,
        "handler": handler,
        "mode": AIMS_REMEDIATION_MODE,
        "message": message,
        "started_at": details.pop("started_at", utc_now()),
        "finished_at": details.pop("finished_at", utc_now()),
    }
    result.update({key: value for key, value in details.items() if value is not None})
    return result


def build_result_from_execution(action, handler, execution):
    return build_remediation_result(
        execution.get("status", "unknown"),
        action,
        handler,
        execution.get("message", "Remediation execution completed without a message."),
        playbook=execution.get("playbook"),
        limit=execution.get("limit"),
        check_mode=execution.get("check_mode"),
        command=execution.get("command"),
        returncode=execution.get("returncode"),
        stdout=execution.get("stdout"),
        stderr=execution.get("stderr"),
        target=execution.get("target"),
        namespace=execution.get("namespace"),
        workload_kind=execution.get("workload_kind"),
        workload_name=execution.get("workload_name"),
        started_at=execution.get("started_at"),
        finished_at=execution.get("finished_at"),
    )


def dispatch_remediation(incident):
    classification = incident.get("classification", {})
    action = classification.get("recommended_action", "manual_review")
    lifecycle = incident.get("lifecycle", {})

    if not lifecycle.get("run_remediation", False):
        return build_remediation_result(
            "skipped",
            action,
            "lifecycle_guard",
            lifecycle.get("message", "Lifecycle state does not require remediation."),
        )

    handlers = {
        "no_op": handle_no_op,
        "manual_review": handle_manual_review,
        "collect_cpu_diagnostics": handle_diagnostics,
        "collect_memory_diagnostics": handle_diagnostics,
        "restart_or_check_exporter": handle_host_availability,
        "clear_temp_or_expand_disk": handle_disk_pressure,
        "restart_container": handle_container_restart,
        "restart_pod_or_rollout_restart": handle_kubernetes_restart,
        "start_or_reboot_ec2": handle_aws_ec2_recovery,
        "run_ansible_playbook": handle_ansible_playbook,
    }

    handler = handlers.get(action, handle_manual_review)
    return handler(incident, action)


def handle_no_op(incident, action):
    return build_remediation_result("skipped", action, "handle_no_op", "No remediation required for this alert.")


def handle_manual_review(incident, action):
    return build_remediation_result(
        "pending_manual_review",
        action,
        "handle_manual_review",
        "No safe automated remediation is available yet.",
    )


def handle_diagnostics(incident, action):
    execution = run_ansible_playbook(action, incident)
    return build_result_from_execution(action, "handle_diagnostics", execution)


def handle_host_availability(incident, action):
    execution = run_ansible_playbook(action, incident)
    return build_result_from_execution(action, "handle_host_availability", execution)


def handle_disk_pressure(incident, action):
    execution = run_ansible_playbook(action, incident)
    return build_result_from_execution(action, "handle_disk_pressure", execution)


def handle_container_restart(incident, action):
    execution = run_docker_container_restart(incident)
    return build_result_from_execution(action, "handle_container_restart", execution)


def handle_kubernetes_restart(incident, action):
    execution = run_kubernetes_remediation(incident)
    return build_result_from_execution(action, "handle_kubernetes_restart", execution)


def handle_aws_ec2_recovery(incident, action):
    instance_id = incident["instance"]

    if AIMS_REMEDIATION_MODE != "active":
        return build_remediation_result(
            "dry_run",
            action,
            "handle_aws_ec2_recovery",
            f"Would {AWS_EC2_ACTION} approved EC2 instance {instance_id} in {AWS_REGION}.",
        )

    result = remediate_ec2_instance(
        instance_id=instance_id,
        region=AWS_REGION,
        action=AWS_EC2_ACTION,
        allowed_instances=AIMS_AWS_ALLOWED_INSTANCE_IDS,
    )

    return build_remediation_result(
        result["status"],
        action,
        "handle_aws_ec2_recovery",
        result["message"],
    )


def handle_ansible_playbook(incident, action):
    execution = run_ansible_playbook(action, incident)
    return build_result_from_execution(action, "handle_ansible_playbook", execution)
