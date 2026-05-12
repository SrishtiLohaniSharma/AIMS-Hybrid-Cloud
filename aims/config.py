import os


BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SECRETS_DIR = os.path.join(BASE_DIR, "secrets")
STATE_DIR = os.path.join(BASE_DIR, "data")
STATE_FILE = os.path.join(STATE_DIR, "aims_state.json")
ANSIBLE_DIR = os.path.join(BASE_DIR, "ansible")
ANSIBLE_INVENTORY_FILE = os.path.join(ANSIBLE_DIR, "inventory", "hosts.ini")
ANSIBLE_PLAYBOOK_DIR = os.path.join(ANSIBLE_DIR, "playbooks")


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


load_env_file(os.path.join(SECRETS_DIR, ".env.txt"))
load_env_file(os.path.join(BASE_DIR, ".env.txt"))

JIRA_DOMAIN = os.getenv("JIRA_DOMAIN", "")
JIRA_EMAIL = os.getenv("JIRA_EMAIL", "")
JIRA_API_TOKEN = os.getenv("JIRA_API_TOKEN", "")
JIRA_PROJECT_KEY = os.getenv("JIRA_PROJECT_KEY", "KAN")
AIMS_ENABLE_JIRA = os.getenv("AIMS_ENABLE_JIRA", "false").strip().lower() == "true"
AIMS_REMEDIATION_MODE = os.getenv("AIMS_REMEDIATION_MODE", "dry_run").strip().lower()
AIMS_LOG_LEVEL = os.getenv("AIMS_LOG_LEVEL", "INFO").upper()
AIMS_ANSIBLE_PLAYBOOK_BIN = os.getenv("AIMS_ANSIBLE_PLAYBOOK_BIN", "ansible-playbook")
AIMS_ANSIBLE_TIMEOUT_SECONDS = int(os.getenv("AIMS_ANSIBLE_TIMEOUT_SECONDS", "120"))
AIMS_ANSIBLE_DEFAULT_LIMIT = os.getenv("AIMS_ANSIBLE_DEFAULT_LIMIT", "local").strip()
AIMS_DOCKER_BIN = os.getenv("AIMS_DOCKER_BIN", "docker")
AIMS_DOCKER_TIMEOUT_SECONDS = int(os.getenv("AIMS_DOCKER_TIMEOUT_SECONDS", "60"))
AIMS_DOCKER_ALLOWED_CONTAINERS = {
    item.strip()
    for item in os.getenv("AIMS_DOCKER_ALLOWED_CONTAINERS", "").split(",")
    if item.strip()
}
AIMS_KUBECTL_BIN = os.getenv("AIMS_KUBECTL_BIN", "kubectl")
AIMS_KUBECTL_TIMEOUT_SECONDS = int(os.getenv("AIMS_KUBECTL_TIMEOUT_SECONDS", "90"))
AIMS_K8S_ALLOWED_NAMESPACES = {
    item.strip()
    for item in os.getenv("AIMS_K8S_ALLOWED_NAMESPACES", "").split(",")
    if item.strip()
}
AIMS_K8S_ALLOWED_WORKLOADS = {
    item.strip()
    for item in os.getenv("AIMS_K8S_ALLOWED_WORKLOADS", "").split(",")
    if item.strip()
}
JIRA_TIMEOUT_SECONDS = int(os.getenv("JIRA_TIMEOUT_SECONDS", "15"))
JIRA_MAX_RETRIES = int(os.getenv("JIRA_MAX_RETRIES", "3"))
JIRA_RETRY_BACKOFF_SECONDS = float(os.getenv("JIRA_RETRY_BACKOFF_SECONDS", "1.5"))
JIRA_RESOLUTION_TRANSITION_NAMES = [
    item.strip()
    for item in os.getenv("JIRA_RESOLUTION_TRANSITION_NAMES", "Done,Resolved,Closed").split(",")
    if item.strip()
]
AWS_REGION = os.getenv("AWS_REGION", "ap-south-1")
AWS_EC2_ACTION = os.getenv("AWS_EC2_ACTION", "start").strip().lower()
AIMS_AWS_ALLOWED_INSTANCE_IDS = {
    item.strip()
    for item in os.getenv("AIMS_AWS_ALLOWED_INSTANCE_IDS", "").split(",")
    if item.strip()
}
