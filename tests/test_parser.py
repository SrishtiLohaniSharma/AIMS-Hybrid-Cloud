import unittest

from aims.parser import parse_alertmanager_payload


class ParserTests(unittest.TestCase):
    def test_parse_alert_uses_alert_labels_before_common_labels(self):
        payload = {
            "receiver": "web.hook",
            "status": "firing",
            "commonLabels": {
                "alertname": "CommonAlert",
                "severity": "warning",
                "environment": "local",
            },
            "commonAnnotations": {
                "summary": "Common summary",
                "description": "Common description",
            },
            "alerts": [
                {
                    "status": "firing",
                    "labels": {
                        "alertname": "HighCPU",
                        "instance": "localhost:9182",
                        "job": "windows",
                        "remediation": "ansible",
                    },
                    "annotations": {"summary": "CPU is high"},
                    "fingerprint": "abc123",
                    "startsAt": "2026-05-10T00:00:00Z",
                    "generatorURL": "http://127.0.0.1:9090/graph",
                }
            ],
        }

        incidents = parse_alertmanager_payload(payload)

        self.assertEqual(len(incidents), 1)
        incident = incidents[0]
        self.assertEqual(incident["alertname"], "HighCPU")
        self.assertEqual(incident["severity"], "warning")
        self.assertEqual(incident["instance"], "localhost:9182")
        self.assertEqual(incident["environment"], "local")
        self.assertEqual(incident["summary"], "CPU is high")
        self.assertEqual(incident["description"], "Common description")
        self.assertEqual(incident["fingerprint"], "abc123")
        self.assertEqual(incident["receiver"], "web.hook")
        self.assertEqual(incident["labels"]["remediation"], "ansible")

    def test_empty_alert_list_is_accepted(self):
        self.assertEqual(parse_alertmanager_payload({"alerts": []}), [])

    def test_alerts_must_be_a_list(self):
        with self.assertRaises(ValueError):
            parse_alertmanager_payload({"alerts": {"status": "firing"}})

    def test_payload_must_be_object(self):
        with self.assertRaises(ValueError):
            parse_alertmanager_payload([])


if __name__ == "__main__":
    unittest.main()
