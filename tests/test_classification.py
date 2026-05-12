import unittest

from aims.classification import classify_incident


def incident(**overrides):
    base = {
        "alertname": "UnknownAlert",
        "severity": "warning",
        "instance": "localhost:9182",
        "job": "windows",
        "environment": "local",
        "remediation": "manual_review",
    }
    base.update(overrides)
    return base


class ClassificationTests(unittest.TestCase):
    def test_cpu_alert_maps_to_diagnostics(self):
        result = classify_incident(incident(alertname="HighCPU"))

        self.assertEqual(result["target_type"], "host")
        self.assertEqual(result["issue_type"], "high_cpu")
        self.assertEqual(result["priority"], "P2")
        self.assertEqual(result["recommended_action"], "collect_cpu_diagnostics")

    def test_smoke_alert_maps_to_no_op(self):
        result = classify_incident(incident(alertname="AIMSPipelineSmokeTest", severity="test"))

        self.assertEqual(result["target_type"], "pipeline")
        self.assertEqual(result["issue_type"], "smoke_test")
        self.assertEqual(result["priority"], "P4")
        self.assertEqual(result["recommended_action"], "no_op")
        self.assertTrue(result["automation_safe"])

    def test_ec2_instance_maps_to_aws_remediation(self):
        result = classify_incident(incident(alertname="InstanceDown", instance="i-0123456789abcdef0"))

        self.assertEqual(result["target_type"], "aws_ec2")
        self.assertEqual(result["issue_type"], "cloud_instance_health")
        self.assertEqual(result["recommended_action"], "start_or_reboot_ec2")

    def test_explicit_remediation_hint_overrides_detected_action(self):
        result = classify_incident(incident(alertname="HighCPU", remediation="docker"))

        self.assertEqual(result["recommended_action"], "restart_container")
        self.assertEqual(result["reason"], "Alert label supplied an explicit remediation hint.")


if __name__ == "__main__":
    unittest.main()
