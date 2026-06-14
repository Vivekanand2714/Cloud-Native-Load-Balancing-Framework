# Kubernetes-Based Load Balancing System — STAMP-VM on AWS

## Project Overview

This project implements **STAMP-VM** (Spatio-Temporal Adaptive Multi-resource Placement for VM-backed Storage), a custom cloud storage load balancing algorithm, and compares it against three algorithms from published research papers.

The system is deployed as a **FastAPI** service on **AWS EKS** (Kubernetes), monitored with **Prometheus + Grafana**, and load-tested with **Apache JMeter**.

---

## Repository Structure

```
Project_1_storage_load/
├── my_algorithm/
│   └── novel_storage_balancer.py   ← STAMP-VM algorithm
├── paper1/
│   ├── cdlb_algorithm.py           ← Paper 1: CDLB
│   └── ddlb_algorithm.py           ← Paper 1: DDLB
├── paper2/
│   └── private_cloud_algorithm.py  ← Paper 2: Private Cloud LB
├── paper3/
│   └── binary_weighted_tree_algorithm.py  ← Paper 3: BWT
├── app/
│   └── main.py                     ← FastAPI backend
├── k8s/
│   ├── namespace.yaml
│   ├── configmap.yaml
│   ├── deployment.yaml             ← 3-replica deployment with HPA
│   ├── service.yaml                ← AWS NLB LoadBalancer
│   └── hpa.yaml                    ← Auto-scales 2–10 pods
├── monitoring/
│   ├── prometheus.yml              ← Prometheus scrape config
│   └── grafana_dashboard.json      ← Pre-built Grafana dashboard
├── load_testing/
│   └── jmeter_test_plan.jmx        ← 100-user ramp-up test
├── deploy/
│   └── deploy_aws_eks.sh           ← One-shot AWS deploy script
├── comparison.py                   ← Runs all 5 algorithms, outputs Excel
├── requirements.txt
├── Dockerfile
└── .dockerignore
```

---

## Algorithm Comparison

Run locally (no cloud needed):

```bash
pip install pandas openpyxl
python comparison.py
```

Opens `comparison_results.xlsx` with sheets:

| Sheet | Contents |
|---|---|
| `summary` | Side-by-side metrics for all 5 algorithms |
| `input_values` | All input parameters with source notes |
| `paper1_cdlb` | CDLB per-server results |
| `paper1_ddlb` | DDLB per-server results |
| `paper2_nodes` | Private Cloud per-node results |
| `paper2_chunks` | Chunk placement log |
| `paper3_nodes` | Binary Weighted Tree per-node results |
| `paper3_blocks` | Block placement log |
| `stamp_vm_nodes` | STAMP-VM per-node results |
| `stamp_vm_placements` | STAMP-VM per-request placement log |

---

## STAMP-VM Algorithm

STAMP-VM scores each candidate node using four sub-scores:

| Score | Weight | What it measures |
|---|---|---|
| Stability | 30% | Projected composite pressure after placement |
| Headroom | 22% | Average remaining capacity across all resources |
| Temporal | 20% | Likelihood of meeting the request deadline |
| Energy | 16% | Useful work per watt of additional power |
| Storage free | 7% | Remaining storage ratio |
| TTL bonus | 5% | Preference for long-lived objects on stable nodes |

After all placements, a rebalance pass migrates objects from overloaded nodes (pressure ≥ 0.78) only when migration gain exceeds migration cost.

---

## Local Development

```bash
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

API docs: http://localhost:8000/docs

Key endpoints:

| Method | Path | Description |
|---|---|---|
| POST | `/place` | Submit a storage request |
| GET | `/nodes` | View all node states |
| POST | `/rebalance` | Trigger a manual rebalance |
| GET | `/metrics` | Prometheus metrics |
| GET | `/health` | Liveness probe |
| GET | `/ready` | Readiness probe |

---

## Docker

```bash
docker build -t stamp-vm-balancer:1.0.0 .
docker run -p 8000:8000 stamp-vm-balancer:1.0.0
```

---

## AWS EKS Deployment

```bash
# Edit AWS_REGION and other vars at the top of the script first
chmod +x deploy/deploy_aws_eks.sh
./deploy/deploy_aws_eks.sh
```

The script:
1. Creates an ECR repository
2. Builds and pushes the Docker image
3. Creates an EKS cluster (t3.medium × 3 nodes)
4. Applies all Kubernetes manifests
5. Prints the NLB DNS endpoint

---

## Monitoring Setup

### Prometheus
Deploy Prometheus with the provided config:
```bash
# Using Helm
helm repo add prometheus-community https://prometheus-community.github.io/helm-charts
helm install prometheus prometheus-community/prometheus \
  --namespace monitoring --create-namespace \
  -f monitoring/prometheus.yml
```

### Grafana
```bash
helm install grafana grafana/grafana \
  --namespace monitoring \
  --set adminPassword=admin
```
Then import `monitoring/grafana_dashboard.json` via the Grafana UI (Dashboards → Import).

---

## Load Testing (Apache JMeter)

1. Open `load_testing/jmeter_test_plan.jmx` in JMeter
2. Update the `HOST` variable to your NLB DNS name
3. Run the test — 100 threads, 60s ramp-up, 5 minutes duration
4. Results saved to `load_testing/results.jtl`

---

## Technologies Used

| Technology | Purpose |
|---|---|
| AWS EC2 / EKS | Cloud infrastructure |
| Kubernetes | Container orchestration |
| Docker | Containerization |
| Python / FastAPI | Backend application |
| Prometheus | Metrics collection |
| Grafana | Visualization |
| Apache JMeter | Load testing |
