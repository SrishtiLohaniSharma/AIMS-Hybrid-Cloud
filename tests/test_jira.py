import unittest

from aims.jira import (
    build_remediation_comment,
    build_resolution_comment,
    find_resolution_transition,
    jira_doc_from_text,
)


class JiraTests(unittest.TestCase):
    def test_jira_doc_from_text_keeps_blank_lines_as_paragraphs(self):
        doc = jira_doc_from_text("Line one\n\nLine three")

        self.assertEqual(doc["type"], "doc")
        self.assertEqual(doc["version"], 1)
        self.assertEqual(len(doc["content"]), 3)
        self.assertEqual(doc["content"][1]["content"][0]["text"], " ")

    def test_find_resolution_transition_matches_configured_names_case_insensitively(self):
        transition = find_resolution_transition([
            {"id": "1", "name": "In Progress"},
            {"id": "2", "name": "done"},
        ])

        self.assertEqual(transition["id"], "2")

    def test_build_remediation_comment_includes_execution_details(self):
        incident = {
            "alertname": "HighCPU",
            "status": "firing",
            "ends_at": "",
            "classification": {
                "priority": "P2",
                "target_type": "host",
                "recommended_action": "collect_cpu_diagnostics",
            },
            "lifecycle": {"action": "open_new_incident"},
            "remediation_result": {
                "status": "dry_run",
                "mode": "dry_run",
                "handler": "handle_diagnostics",
                "message": "Would run command",
                "playbook": "collect_diagnostics.yml",
                "limit": "local",
                "check_mode": True,
                "command": "ansible-playbook --check",
                "returncode": 0,
            },
        }

        comment = build_remediation_comment(incident)

        self.assertIn("Playbook: collect_diagnostics.yml", comment)
        self.assertIn("Limit: local", comment)
        self.assertIn("Command:", comment)
        self.assertIn("ansible-playbook --check", comment)

    def test_build_resolution_comment_uses_state_resolved_at(self):
        incident = {
            "alertname": "NodeDown",
            "status": "resolved",
            "fingerprint": "abc123",
            "instance": "localhost:9182",
            "generator_url": "http://127.0.0.1:9090/graph",
            "lifecycle": {"action": "close_existing_incident"},
            "state_record": {"resolved_at": "2026-05-10T00:00:00Z"},
        }

        comment = build_resolution_comment(incident)

        self.assertIn("AIMS resolution update", comment)
        self.assertIn("Resolved At: 2026-05-10T00:00:00Z", comment)
        self.assertIn("Source: http://127.0.0.1:9090/graph", comment)


if __name__ == "__main__":
    unittest.main()
