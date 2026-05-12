# AWS Grafana Demo Setup

Use this guide to make the AWS side visible in Grafana for the hybrid-cloud AIMS demo.

## Goal

Show that AIMS is monitoring both:

- local/on-prem style metrics from Windows Exporter, and
- AWS EC2 metrics from Node Exporter or Windows Exporter on an EC2 instance.

## Current Problem

Grafana only shows data that Prometheus has scraped.

Before this setup, Prometheus only scraped:

```text
localhost:9090
localhost:9182
```

That means Grafana had no AWS time series to graph.

## Step 1: Start The AWS Instance

In AWS Console:

1. Open **EC2**.
2. Click **Instances**.
3. Select your demo instance.
4. Click **Instance state**.
5. Click **Start instance**.
6. Wait for **Instance state = Running**.
7. Wait for **Status checks = 2/2 checks passed**.

## Step 2: Install An Exporter On EC2

### Option A: Linux EC2

SSH into the instance:

```powershell
ssh -i C:\path\to\your-key.pem ubuntu@YOUR_EC2_PUBLIC_IP
```

Install Node Exporter:

```bash
sudo apt update
sudo apt install -y prometheus-node-exporter
sudo systemctl enable prometheus-node-exporter
sudo systemctl start prometheus-node-exporter
sudo systemctl status prometheus-node-exporter
```

Check metrics from inside EC2:

```bash
curl http://127.0.0.1:9100/metrics
```

Expected: many lines of metrics such as:

```text
node_cpu_seconds_total
node_memory_MemAvailable_bytes
node_filesystem_avail_bytes
```

### Option B: Windows EC2

Install Windows Exporter on the Windows EC2 instance and expose:

```text
http://EC2_PUBLIC_IP:9182/metrics
```

Use port `9182` instead of `9100` in `configs/aws_targets.yml`.

## Step 3: Open AWS Security Group Port

In AWS Console:

1. Go to **EC2**.
2. Select your instance.
3. Click the **Security** tab.
4. Click the security group.
5. Click **Edit inbound rules**.
6. Add rule:

```text
Type: Custom TCP
Port: 9100
Source: My IP
Description: Prometheus scrape Node Exporter for AIMS demo
```

For Windows Exporter, use port `9182`.

Do not use `0.0.0.0/0` unless it is only temporary for a controlled demo.

## Step 4: Update Prometheus AWS Target

Open:

```text
configs/aws_targets.yml
```

By default this file contains:

```yaml
[]
```

That means AWS scraping is disabled until you intentionally add a target.

Use this template from `configs/aws_targets.example.yml`:

```yaml
- targets:
    - "REPLACE_WITH_EC2_PUBLIC_IP:9100"
  labels:
    cloud: "aws"
    environment: "aws"
    remediation: "manual_review"
    instance_id: "REPLACE_WITH_INSTANCE_ID"
    role: "demo-ec2"
```

With your real values:
Then replace it with your real values:

```yaml
- targets:
    - "13.201.xx.xx:9100"
  labels:
    cloud: "aws"
    environment: "aws"
    remediation: "manual_review"
    instance_id: "i-0123456789abcdef0"
    role: "demo-ec2"
```

## Step 5: Validate Prometheus Config

Run from the project folder:

```powershell
.\tools\prometheus-3.11.2.windows-amd64\promtool.exe check config .\configs\prometheus.yml
```

Expected:

```text
SUCCESS
```

## Step 6: Restart Prometheus

Restart the AIMS stack:

```bat
scripts\Start_Project.bat
```

Or restart only the Prometheus window if listener and Alertmanager are already running.

## Step 7: Check Prometheus Target

Open:

```text
http://127.0.0.1:9090/targets
```

Look for:

```text
job="aws_node"
```

Expected:

```text
State: UP
```

If it is down, check:

- EC2 instance is running.
- Node Exporter is running.
- Security group allows your current public IP on port `9100`.
- Windows firewall or Linux firewall allows the exporter port.
- `configs/aws_targets.yml` has the correct public IP and port.

## Step 8: Prometheus Queries For AWS

In Prometheus, open:

```text
http://127.0.0.1:9090/graph
```

Try:

```promql
up{environment="aws"}
```

Linux Node Exporter CPU:

```promql
100 - (avg by(instance) (rate(node_cpu_seconds_total{environment="aws",mode="idle"}[5m])) * 100)
```

Linux Node Exporter memory:

```promql
100 * (1 - (node_memory_MemAvailable_bytes{environment="aws"} / node_memory_MemTotal_bytes{environment="aws"}))
```

Linux Node Exporter disk:

```promql
100 * (1 - (node_filesystem_avail_bytes{environment="aws",fstype!~"tmpfs|overlay"} / node_filesystem_size_bytes{environment="aws",fstype!~"tmpfs|overlay"}))
```

## Step 9: Create Grafana Panels

Open Grafana:

```text
http://127.0.0.1:3000
```

Steps:

1. Click **Dashboards**.
2. Click **New**.
3. Click **New dashboard**.
4. Click **Add visualization**.
5. Select Prometheus as the data source.

Panel 1: AWS Target Up

```promql
up{environment="aws"}
```

Panel title:

```text
AWS EC2 Target Status
```

Panel 2: AWS CPU

```promql
100 - (avg by(instance) (rate(node_cpu_seconds_total{environment="aws",mode="idle"}[5m])) * 100)
```

Panel title:

```text
AWS EC2 CPU Usage
```

Panel 3: AWS Memory

```promql
100 * (1 - (node_memory_MemAvailable_bytes{environment="aws"} / node_memory_MemTotal_bytes{environment="aws"}))
```

Panel title:

```text
AWS EC2 Memory Usage
```

Panel 4: AWS Disk

```promql
100 * (1 - (node_filesystem_avail_bytes{environment="aws",fstype!~"tmpfs|overlay"} / node_filesystem_size_bytes{environment="aws",fstype!~"tmpfs|overlay"}))
```

Panel title:

```text
AWS EC2 Disk Usage
```

## Demo Line

Say this in the recording:

> This dashboard proves the hybrid-cloud part of AIMS. The local Windows machine is monitored through Windows Exporter, while the AWS EC2 instance is monitored through Node Exporter. Prometheus stores both local and cloud metrics, Grafana visualizes both, and Alertmanager can send either type of alert into the same AIMS incident automation pipeline.
