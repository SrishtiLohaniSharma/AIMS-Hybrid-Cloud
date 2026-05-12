# Credential Rotation Notes

This project must not store long-lived Jira, AWS, SSH, or Kubernetes credentials in source files.

## Current Codebase Check

A local scan found no obvious AWS access-key IDs, AWS secret-key variable names, or private-key blocks in the project source.

Still, if an AWS access key was ever pasted into this codebase, terminal output, screenshots, chat, or Git history, rotate it in AWS IAM.

## AWS Access Key Rotation

Rotate outside this repository:

1. Open AWS IAM.
2. Find the IAM user or role that owns the exposed access key.
3. Create a new access key only if one is still needed.
4. Update your local AWS credential source, such as the AWS CLI profile, environment variables, or secure credential manager.
5. Disable the old key.
6. Confirm AIMS still works in `AIMS_REMEDIATION_MODE=dry_run`.
7. Delete the old key after validation.

Do not put the new key in:

- Python files
- README files
- Prometheus or Alertmanager config
- Ansible inventory
- Screenshots
- Git-tracked `.env` files

## Local Secret Locations

Allowed local-only file:

```text
secrets/.env.txt
```

This file is ignored by Git.

For AWS, prefer standard credential resolution:

- AWS CLI profile
- environment variables outside the repo
- IAM role when running on AWS
- secure credential manager

## Git Ignore Coverage

The project ignores common local secret material:

- `.env` and `.env.*`
- `secrets/.env.txt`
- `*.pem`
- `*.key`
- `*.ppk`
- `*.p12`
- `*.pfx`
- local credential filenames such as `credentials`
