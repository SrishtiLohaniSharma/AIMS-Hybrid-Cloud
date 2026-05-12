import json
import os

import requests
from requests.auth import HTTPBasicAuth


BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SECRETS_DIR = os.path.join(BASE_DIR, "secrets")


def load_env_file(path):
    if not os.path.exists(path):
        return

    with open(path, "r", encoding="utf-8") as env_file:
        for line in env_file:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def require_env(name):
    value = os.getenv(name)
    if not value:
        raise RuntimeError(f"Missing required environment variable: {name}")
    return value


def trigger_jira_alert():
    jira_domain = require_env("JIRA_DOMAIN").rstrip("/")
    jira_email = require_env("JIRA_EMAIL")
    jira_api_token = require_env("JIRA_API_TOKEN")
    jira_project_key = os.getenv("JIRA_PROJECT_KEY", "KAN")

    url = f"{jira_domain}/rest/api/3/issue"
    auth = HTTPBasicAuth(jira_email, jira_api_token)
    headers = {"Accept": "application/json", "Content-Type": "application/json"}

    payload = json.dumps({
        "fields": {
            "project": {"key": jira_project_key},
            "summary": "M.Tech Project Alert: Node Failure",
            "description": {
                "type": "doc",
                "version": 1,
                "content": [
                    {
                        "type": "paragraph",
                        "content": [
                            {
                                "text": "Critical incident detected by AIMS Automation.",
                                "type": "text",
                            }
                        ],
                    }
                ],
            },
            "issuetype": {"name": "Task"},
        }
    })

    print("Connecting to Jira API...")
    return requests.post(url, data=payload, headers=headers, auth=auth, timeout=15)


if __name__ == "__main__":
    load_env_file(os.path.join(SECRETS_DIR, ".env.txt"))
    load_env_file(os.path.join(BASE_DIR, ".env.txt"))
    result = trigger_jira_alert()

    print("\n--- RESULTS START HERE ---")
    print(f"Status Code: {result.status_code}")
    if result.status_code == 201:
        print("Success! Ticket created in Jira.")
    else:
        print("Error details:")
        print(result.text)
    print("--- RESULTS END HERE ---\n")
