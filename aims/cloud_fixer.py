import json
import os
import re

import boto3
from botocore.exceptions import BotoCoreError, ClientError

from aims.config import BASE_DIR, SECRETS_DIR
from aims.config import load_env_file


INSTANCE_ID_PATTERN = re.compile(r"^i-[a-fA-F0-9]{8,17}$")


def parse_allowlist(value):
    return {item.strip() for item in value.split(",") if item.strip()}


def is_valid_instance_id(instance_id):
    return bool(INSTANCE_ID_PATTERN.match(instance_id or ""))


def validate_instance(instance_id, allowed_instances):
    if not is_valid_instance_id(instance_id):
        raise ValueError(f"Invalid EC2 instance id: {instance_id}")

    if allowed_instances and instance_id not in allowed_instances:
        raise PermissionError(f"EC2 instance is not in AIMS_AWS_ALLOWED_INSTANCE_IDS: {instance_id}")


def build_result(status, action, instance_id, region, message, response=None):
    return {
        "status": status,
        "action": action,
        "instance_id": instance_id,
        "region": region,
        "message": message,
        "aws_response": response,
    }


def remediate_ec2_instance(instance_id, region, action="start", allowed_instances=None):
    allowed_instances = allowed_instances or set()
    validate_instance(instance_id, allowed_instances)

    ec2 = boto3.client("ec2", region_name=region)

    try:
        if action == "start":
            response = ec2.start_instances(InstanceIds=[instance_id])
            return build_result("success", action, instance_id, region, "Start signal sent.", response)

        if action == "reboot":
            response = ec2.reboot_instances(InstanceIds=[instance_id])
            return build_result("success", action, instance_id, region, "Reboot signal sent.", response)

        raise ValueError(f"Unsupported EC2 remediation action: {action}")
    except (BotoCoreError, ClientError) as error:
        return build_result("failed", action, instance_id, region, str(error))


if __name__ == "__main__":
    load_env_file(os.path.join(SECRETS_DIR, ".env.txt"))
    load_env_file(os.path.join(BASE_DIR, ".env.txt"))

    target_instance = os.getenv("AWS_INSTANCE_ID", "")
    target_region = os.getenv("AWS_REGION", "ap-south-1")
    target_action = os.getenv("AWS_EC2_ACTION", "start")
    allowlist = parse_allowlist(os.getenv("AIMS_AWS_ALLOWED_INSTANCE_IDS", ""))

    result = remediate_ec2_instance(target_instance, target_region, target_action, allowlist)
    print(json.dumps(result, indent=2, default=str))
