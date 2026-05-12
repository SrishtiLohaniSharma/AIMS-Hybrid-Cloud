import unittest

from aims.classification import classify_incident
from aims.lifecycle import determine_lifecycle_action
from aims.remediation import dispatch_remediation


def incident(**overrides):
    base = {
        "labels": {},
        "annotations": {},
        "status": "firing",
        "alertname": "HighCPU",
        "severity": "warning",
        "instance": "localhost:9182",
        "job": "windows",
        "environment": "local",
        "remediation": "manual_review",
        "fingerprint": "test-fingerprint",
        "starts_at": "",
        "ends_at": "",
        "summary": "",
        "description": "",
        "generator_url": "",
        "receiver": "test",
    }
    base.update(overrides)
    base["classification"] = classify_incident(base)
    base["lifecycle"] = determine_lifecycle_action(base, None)
    return base


class RemediationTests(unittest.TestCase):
    def test_cpu_remediation_returns_ansible_dry_run_result(self):
        result = dispatch_remediation(incident(labels={"ansible_limit": "local"}))

        self.assertEqual(result["status"], "dry_run")
        self.assertEqual(result["action"], "collect_cpu_diagnostics")
        self.assertEqual(result["handler"], "handle_diagnostics")
        self.assertEqual(result["playbook"], "collect_diagnostics.yml")
        self.assertEqual(result["limit"], "local")
        self.assertTrue(result["check_mode"])
        self.assertIn("ansible-playbook", result["command"])
        self.assertIn("--check", result["command"])

    def test_duplicate_firing_skips_remediation(self):
        duplicate = incident()
        duplicate["lifecycle"] = determine_lifecycle_action(duplicate, {"status": "active"})

        result = dispatch_remediation(duplicate)

        self.assertEqual(result["status"], "skipped")
        self.assertEqual(result["handler"], "lifecycle_guard")

    def test_explicit_unapproved_ansible_playbook_is_blocked(self):
        test_incident = incident(
            remediation="ansible",
            labels={
                "ansible_playbook": "dangerous.yml",
                "ansible_limit": "local",
            },
        )

        result = dispatch_remediation(test_incident)

        self.assertEqual(result["status"], "blocked")
        self.assertIn("approved playbook allowlist", result["message"])

    def test_no_op_smoke_alert_is_skipped(self):
        result = dispatch_remediation(incident(alertname="AIMSPipelineSmokeTest", severity="test"))

        self.assertEqual(result["status"], "skipped")
        self.assertEqual(result["handler"], "handle_no_op")

    def test_docker_container_restart_returns_dry_run_command(self):
        result = dispatch_remediation(incident(
            alertname="ContainerDown",
            job="cadvisor",
            remediation="docker",
            labels={"container": "api"},
        ))

        self.assertEqual(result["status"], "dry_run")
        self.assertEqual(result["action"], "restart_container")
        self.assertEqual(result["handler"], "handle_container_restart")
        self.assertEqual(result["target"], "api")
        self.assertIn("docker restart api", result["command"])

    def test_docker_container_restart_requires_container_label(self):
        result = dispatch_remediation(incident(
            alertname="ContainerDown",
            job="cadvisor",
            remediation="docker",
            labels={},
        ))

        self.assertEqual(result["status"], "blocked")
        self.assertIn("requires a container", result["message"])

    def test_kubernetes_deployment_returns_rollout_restart_dry_run(self):
        result = dispatch_remediation(incident(
            alertname="DeploymentReplicasUnavailable",
            job="kubernetes",
            remediation="k8s",
            labels={"namespace": "default", "deployment": "api"},
        ))

        self.assertEqual(result["status"], "dry_run")
        self.assertEqual(result["action"], "restart_pod_or_rollout_restart")
        self.assertEqual(result["handler"], "handle_kubernetes_restart")
        self.assertEqual(result["target"], "default/deployment/api")
        self.assertIn("kubectl rollout restart deployment/api -n default", result["command"])

    def test_kubernetes_pod_returns_delete_pod_dry_run(self):
        result = dispatch_remediation(incident(
            alertname="PodCrashLooping",
            job="kubernetes",
            remediation="k8s",
            labels={"namespace": "default", "pod": "api-123"},
        ))

        self.assertEqual(result["status"], "dry_run")
        self.assertEqual(result["target"], "default/pod/api-123")
        self.assertIn("kubectl delete pod api-123 -n default", result["command"])

    def test_kubernetes_remediation_requires_pod_or_deployment_label(self):
        result = dispatch_remediation(incident(
            alertname="PodCrashLooping",
            job="kubernetes",
            remediation="k8s",
            labels={"namespace": "default"},
        ))

        self.assertEqual(result["status"], "blocked")
        self.assertIn("requires a deployment or pod", result["message"])


if __name__ == "__main__":
    unittest.main()
