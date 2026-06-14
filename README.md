# Cloud Load Balancing Algorithms — AWS EKS Deployment

**Semester 6 | Cloud Computing | Amrita Vishwa Vidyapeetham**

This project implements and deploys two novel cloud load balancing algorithms as production-ready REST APIs on Amazon EKS, with full Kubernetes orchestration, Prometheus monitoring, and Grafana dashboards.

---

## Table of Contents

1. [Project Overview](#1-project-overview)
2. [Algorithms](#2-algorithms)
3. [Architecture](#3-architecture)
4. [Directory Structure](#4-directory-structure)
5. [Prerequisites](#5-prerequisites)
6. [Quick Start — Full Deployment](#6-quick-start--full-deployment)
7. [Step-by-Step AWS Commands](#7-step-by-step-aws-commands)
8. [API Reference](#8-api-reference)
9. [Kubernetes Features Explained](#9-kubernetes-features-explained)
10. [Monitoring with Prometheus and Grafana](#10-monitoring-with-prometheus-and-grafana)
11. [Local Development and Testing](#11-local-development-and-testing)
12. [Screenshots Required for Report](#12-screenshots-required-for-report)
13. [Live Demo Guide for Faculty](#13-live-demo-guide-for-faculty)
14. [Troubleshooting](#14-troubleshooting)

---

## 1. Project Overview

| Item | Details |
|------|---------|
| **Project 1** | STAMP-VM — Storage Load Balancing Algorithm |
| **Project 2** | AMRLB — CPU/Task Scheduling Algorithm |
| **Cloud Platform** | Amazon Web Services (AWS) |
| **Container Orchestration** | Amazon EKS (Kubernetes) |
| **Container Registry** | Amazon ECR |
| **API Framework** | FastAPI (Python 3.11) |
| **Monitoring** | Prometheus + Grafana |
| **Load Balancer** | AWS Network Load Balancer |

---

## 2. Algorithms

### 2.1 STAMP-VM (Project 1 — Storage Load Balancing)

**Full name:** Spatio-Temporal Adaptive Multi-resource Placement for VM-backed Storage

STAMP-VM places incoming storage requests across VM-backed nodes using a composite score built from four sub-scores:

| Sub-score | Weight | What it measures |
|-----------|--------|-----------------|
| Stability | 30% | Projected composite pressure after placement |
| Headroom | 22% | Average remaining capacity across VM, CPU, memory, power, storage |
| Temporal | 20% | Probability of meeting the request deadline |
| Energy | 16% | Energy efficiency of the placement |
| Storage ratio | 7% | Remaining free storage fraction |
| TTL bonus | 5% | Preference for longer-lived objects |

After all requests are placed, a rebalance pass migrates objects from overloaded nodes (composite pressure ≥ 0.78) to underloaded nodes, only when migration gain exceeds migration cost.

**API endpoints:**
- `POST /api/v1/simulate` — run with custom nodes and requests
- `GET  /api/v1/demo` — run with built-in example data

### 2.2 AMRLB (Project 2 — CPU Load Balancing)

**Full name:** Adaptive Multi-Resource Load Balancer

AMRLB schedules tasks across heterogeneous VMs using a composite score:

```
score = predicted_finish_time
      + queue_depth × 5.0
      + bandwidth_fit_penalty × 8.0
      + cpu_fit_penalty × 20.0
      + ram_fit_penalty × 14.0
      - vm_mips × 0.03
```

After initial assignment, up to 10 rebalance iterations move tasks from the bottleneck VM to the most underloaded VM, accepting the move only if makespan improves and response time does not degrade by more than 2%.

**API endpoints:**
- `POST /api/v1/schedule` — schedule custom tasks on custom VMs
- `POST /api/v1/generate-and-schedule` — generate synthetic workload and schedule
- `GET  /api/v1/demo` — run with built-in 60-task workload

---

## 3. Architecture

```
┌─────────────────────────────────────────────────────────────────────┐
│                        AWS Cloud                                     │
│                                                                      │
│  ┌──────────────────────────────────────────────────────────────┐   │
│  │                    Amazon EKS Cluster                         │   │
│  │                  (3 × t3.medium nodes)                        │   │
│  │                                                               │   │
│  │  Namespace: cloud-algorithms                                  │   │
│  │  ┌─────────────────────┐  ┌─────────────────────┐            │   │
│  │  │  STAMP-VM Pods (2)  │  │  AMRLB Pods (2)     │            │   │
│  │  │  FastAPI :8000      │  │  FastAPI :8001       │            │   │
│  │  │  HPA: 2-8 replicas  │  │  HPA: 2-8 replicas  │            │   │
│  │  └──────────┬──────────┘  └──────────┬──────────┘            │   │
│  │             │                         │                        │   │
│  │  ┌──────────▼──────────┐  ┌──────────▼──────────┐            │   │
│  │  │  K8s Service (LB)   │  │  K8s Service (LB)   │            │   │
│  │  └──────────┬──────────┘  └──────────┬──────────┘            │   │
│  │             │                         │                        │   │
│  │  Namespace: monitoring                                         │   │
│  │  ┌──────────────────────────────────────────────┐             │   │
│  │  │  Prometheus (scrapes /metrics from all pods) │             │   │
│  │  │  Grafana   (dashboards + LoadBalancer svc)   │             │   │
│  │  └──────────────────────────────────────────────┘             │   │
│  └──────────────────────────────────────────────────────────────┘   │
│                                                                      │
│  ┌──────────────────────┐  ┌──────────────────────┐                 │
│  │  AWS NLB (STAMP-VM)  │  │  AWS NLB (AMRLB)     │                 │
│  │  http://<hostname>   │  │  http://<hostname>   │                 │
│  └──────────────────────┘  └──────────────────────┘                 │
│                                                                      │
│  ┌──────────────────────────────────────────────────────────────┐   │
│  │  Amazon ECR                                                   │   │
│  │  stampvm-storage-balancer:latest                              │   │
│  │  amrlb-cpu-load-balancer:latest                               │   │
│  └──────────────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────────────┘
```

---

## 4. Directory Structure

```
sem_project/
├── deploy.sh                          # Master deployment script
├── README.md                          # This file
├── monitoring/
│   ├── prometheus-values.yaml         # Helm values for kube-prometheus-stack
│   └── grafana-dashboard-configmap.yaml
│
├── Project_1_storage_load/
│   ├── Dockerfile
│   ├── requirements.txt
│   ├── app/
│   │   └── main.py                    # FastAPI app for STAMP-VM
│   ├── my_algorithm/
│   │   └── novel_storage_balancer.py  # STAMP-VM algorithm
│   └── k8s/
│       ├── namespace.yaml
│       ├── configmap.yaml
│       ├── deployment.yaml
│       ├── service.yaml
│       └── hpa.yaml
│
└── Project_2_cpu_load/
    ├── Dockerfile
    ├── requirements.txt
    ├── app/
    │   └── main.py                    # FastAPI app for AMRLB
    ├── My Project/
    │   └── project_algorithm.py       # AMRLB algorithm
    ├── paper_algorithms/
    │   └── core.py                    # Shared data structures
    └── k8s/
        ├── namespace.yaml
        ├── configmap.yaml
        ├── deployment.yaml
        ├── service.yaml
        └── hpa.yaml
```

---

## 5. Prerequisites

Install these tools before running the deployment:

```bash
# AWS CLI v2
# https://docs.aws.amazon.com/cli/latest/userguide/install-cliv2.html
aws --version

# eksctl
# https://eksctl.io/installation/
eksctl version

# kubectl
# https://kubernetes.io/docs/tasks/tools/
kubectl version --client

# Helm 3
# https://helm.sh/docs/intro/install/
helm version

# Docker Desktop
docker --version

# Configure AWS credentials
aws configure
# Enter: AWS Access Key ID, Secret Access Key, Region (e.g. us-east-1), output format (json)
```

---

## 6. Quick Start — Full Deployment

```bash
# 1. Clone / navigate to the project
cd sem_project

# 2. Edit deploy.sh — set your AWS account ID and region
#    AWS_ACCOUNT_ID="your-12-digit-account-id"
#    AWS_REGION="us-east-1"

# 3. Make executable and run
chmod +x deploy.sh
./deploy.sh
```

The script takes approximately 20 minutes on first run (EKS cluster creation dominates).

---

## 7. Step-by-Step AWS Commands

If you prefer to run each step manually:

### 7.1 Configure AWS CLI

```bash
aws configure
# AWS Access Key ID: <your-key>
# AWS Secret Access Key: <your-secret>
# Default region: us-east-1
# Default output format: json
```

### 7.2 Create ECR Repositories

```bash
# STAMP-VM repository
aws ecr create-repository \
    --repository-name stampvm-storage-balancer \
    --region us-east-1 \
    --image-scanning-configuration scanOnPush=true

# AMRLB repository
aws ecr create-repository \
    --repository-name amrlb-cpu-load-balancer \
    --region us-east-1 \
    --image-scanning-configuration scanOnPush=true
```

### 7.3 Authenticate Docker to ECR

```bash
aws ecr get-login-password --region us-east-1 | \
    docker login --username AWS --password-stdin \
    123456789012.dkr.ecr.us-east-1.amazonaws.com
```

### 7.4 Build and Push Docker Images

```bash
# STAMP-VM
cd Project_1_storage_load
docker build -t stampvm-storage-balancer:latest .
docker tag stampvm-storage-balancer:latest \
    123456789012.dkr.ecr.us-east-1.amazonaws.com/stampvm-storage-balancer:latest
docker push \
    123456789012.dkr.ecr.us-east-1.amazonaws.com/stampvm-storage-balancer:latest

# AMRLB
cd ../Project_2_cpu_load
docker build -t amrlb-cpu-load-balancer:latest .
docker tag amrlb-cpu-load-balancer:latest \
    123456789012.dkr.ecr.us-east-1.amazonaws.com/amrlb-cpu-load-balancer:latest
docker push \
    123456789012.dkr.ecr.us-east-1.amazonaws.com/amrlb-cpu-load-balancer:latest
```

### 7.5 Create EKS Cluster

```bash
eksctl create cluster \
    --name cloud-algorithms-cluster \
    --region us-east-1 \
    --nodegroup-name standard-workers \
    --node-type t3.medium \
    --nodes 3 \
    --nodes-min 2 \
    --nodes-max 6 \
    --managed \
    --with-oidc \
    --alb-ingress-access
```

> This takes approximately 15 minutes.

### 7.6 Connect kubectl to EKS

```bash
aws eks update-kubeconfig \
    --name cloud-algorithms-cluster \
    --region us-east-1

# Verify connection
kubectl get nodes
```

### 7.7 Install metrics-server (required for HPA)

```bash
kubectl apply -f \
    https://github.com/kubernetes-sigs/metrics-server/releases/latest/download/components.yaml
```

### 7.8 Update Image References in Manifests

```bash
# Replace placeholder with your actual ECR image URI
# In Project_1_storage_load/k8s/deployment.yaml, change:
#   <AWS_ACCOUNT_ID>.dkr.ecr.<REGION>.amazonaws.com/stampvm-storage-balancer:latest
# to:
#   123456789012.dkr.ecr.us-east-1.amazonaws.com/stampvm-storage-balancer:latest

# Same for Project_2_cpu_load/k8s/deployment.yaml
```

### 7.9 Deploy Kubernetes Resources

```bash
cd sem_project

# Create shared namespace
kubectl apply -f Project_1_storage_load/k8s/namespace.yaml

# Deploy STAMP-VM
kubectl apply -f Project_1_storage_load/k8s/configmap.yaml
kubectl apply -f Project_1_storage_load/k8s/deployment.yaml
kubectl apply -f Project_1_storage_load/k8s/service.yaml
kubectl apply -f Project_1_storage_load/k8s/hpa.yaml

# Deploy AMRLB
kubectl apply -f Project_2_cpu_load/k8s/configmap.yaml
kubectl apply -f Project_2_cpu_load/k8s/deployment.yaml
kubectl apply -f Project_2_cpu_load/k8s/service.yaml
kubectl apply -f Project_2_cpu_load/k8s/hpa.yaml

# Verify
kubectl get pods -n cloud-algorithms
kubectl get svc  -n cloud-algorithms
kubectl get hpa  -n cloud-algorithms
```

### 7.10 Install Prometheus and Grafana

```bash
helm repo add prometheus-community https://prometheus-community.github.io/helm-charts
helm repo update

kubectl create namespace monitoring

kubectl apply -f monitoring/grafana-dashboard-configmap.yaml

helm install monitoring prometheus-community/kube-prometheus-stack \
    --namespace monitoring \
    -f monitoring/prometheus-values.yaml \
    --wait --timeout 10m

# Get Grafana LoadBalancer URL
kubectl get svc monitoring-grafana -n monitoring
```

### 7.11 Get Service URLs

```bash
# STAMP-VM external URL
kubectl get svc stampvm-storage-balancer -n cloud-algorithms \
    -o jsonpath='{.status.loadBalancer.ingress[0].hostname}'

# AMRLB external URL
kubectl get svc amrlb-cpu-load-balancer -n cloud-algorithms \
    -o jsonpath='{.status.loadBalancer.ingress[0].hostname}'

# Grafana URL
kubectl get svc monitoring-grafana -n monitoring \
    -o jsonpath='{.status.loadBalancer.ingress[0].hostname}'
```

---

## 8. API Reference

### STAMP-VM Storage Balancer (port 80 → container 8000)

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/` | API info |
| GET | `/health` | Health check |
| GET | `/docs` | Swagger UI |
| GET | `/redoc` | ReDoc UI |
| GET | `/metrics` | Prometheus metrics |
| POST | `/api/v1/simulate` | Run STAMP-VM with custom input |
| GET | `/api/v1/demo` | Run with built-in example |

**Example POST /api/v1/simulate:**

```bash
curl -X POST http://<STAMPVM_LB>/api/v1/simulate \
  -H "Content-Type: application/json" \
  -d '{
    "nodes": [
      {
        "node_id": "VM-N1", "vm_capacity": 12, "active_vms": 4,
        "cpu_utilization": 0.42, "memory_utilization": 0.38,
        "power_utilization": 0.35, "storage_capacity_gb": 40.0,
        "used_storage_gb": 15.0, "base_latency_ms": 8.0,
        "bandwidth_gbps": 4.5, "idle_power_watts": 120.0, "max_power_watts": 310.0
      }
    ],
    "requests": [
      {
        "request_id": "R1", "size_gb": 2.4, "cpu_demand": 0.06,
        "memory_demand": 0.05, "io_intensity": 0.50,
        "deadline_ms": 9000.0, "ttl_hours": 6.0
      }
    ],
    "rebalance_rounds": 2
  }'
```

### AMRLB CPU Load Balancer (port 80 → container 8001)

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/` | API info |
| GET | `/health` | Health check |
| GET | `/docs` | Swagger UI |
| GET | `/redoc` | ReDoc UI |
| GET | `/metrics` | Prometheus metrics |
| POST | `/api/v1/schedule` | Schedule custom tasks on custom VMs |
| POST | `/api/v1/generate-and-schedule` | Generate synthetic workload and schedule |
| GET | `/api/v1/demo` | Run with built-in 60-task workload |

**Example POST /api/v1/generate-and-schedule:**

```bash
curl -X POST http://<AMRLB_LB>/api/v1/generate-and-schedule \
  -H "Content-Type: application/json" \
  -d '{
    "num_tasks": 60,
    "seed": 11,
    "min_length": 20000,
    "max_length": 400000,
    "arrival_min_gap": 0.0,
    "arrival_max_gap": 4.0,
    "min_ram": 128,
    "max_ram": 1024,
    "min_cpu": 1,
    "max_cpu": 2
  }'
```

---

## 9. Kubernetes Features Explained

### Scheduling

Kubernetes schedules pods onto nodes based on resource requests (`cpu: 250m`, `memory: 256Mi`). The `topologySpreadConstraints` in both deployments ensure pods are spread across different physical nodes, preventing a single node failure from taking down all replicas.

### Self-Healing

Three probes are configured on every pod:
- **Liveness probe** (`/health` every 20s): if it fails 3 times, Kubernetes restarts the container automatically.
- **Readiness probe** (`/health` every 10s): traffic is only sent to pods that pass this check.
- **Startup probe**: gives the app up to 50 seconds to start before liveness kicks in.

The `restartPolicy: Always` ensures crashed containers are restarted without manual intervention.

### Scaling

The HPA (HorizontalPodAutoscaler) watches CPU and memory metrics from the metrics-server:
- Scales **up** when average CPU > 60% or memory > 70%, adding up to 2 pods per minute.
- Scales **down** after a 120-second stabilization window, removing 1 pod per minute.
- Minimum 2 replicas, maximum 8 replicas per service.

### Load Balancing

Kubernetes Services of type `LoadBalancer` provision an AWS Network Load Balancer. The NLB distributes incoming HTTP requests across all healthy pod replicas using round-robin. The `kube-proxy` on each node handles internal cluster load balancing using iptables rules.

---

## 10. Monitoring with Prometheus and Grafana

### Prometheus Metrics Exposed

**STAMP-VM:**
- `stampvm_requests_total` — request count by method/endpoint/status
- `stampvm_request_duration_seconds` — request latency histogram
- `stampvm_algorithm_duration_seconds` — algorithm execution time histogram
- `stampvm_placements_total` — cumulative successful placements
- `stampvm_rejections_total` — cumulative rejected requests
- `stampvm_migrations_total` — cumulative migrations performed

**AMRLB:**
- `amrlb_requests_total` — request count by method/endpoint/status
- `amrlb_request_duration_seconds` — request latency histogram
- `amrlb_algorithm_duration_seconds` — algorithm execution time histogram
- `amrlb_tasks_scheduled_total` — cumulative tasks scheduled
- `amrlb_migrations_total` — cumulative migration overhead

### Accessing Grafana

```bash
# Get Grafana URL
kubectl get svc monitoring-grafana -n monitoring

# Login
# URL:      http://<grafana-lb-hostname>
# Username: admin
# Password: CloudProject2024!
```

Navigate to **Dashboards → Cloud Algorithms** to see the pre-built dashboard.

### Useful Prometheus Queries

```promql
# API request rate
rate(stampvm_requests_total[1m])

# P99 algorithm latency
histogram_quantile(0.99, rate(stampvm_algorithm_duration_seconds_bucket[5m]))

# Pod CPU usage
rate(container_cpu_usage_seconds_total{namespace="cloud-algorithms"}[1m]) * 100

# HPA replica count
kube_horizontalpodautoscaler_status_current_replicas{namespace="cloud-algorithms"}
```

---

## 11. Local Development and Testing

### Run locally without Docker

```bash
# Project 1
cd Project_1_storage_load
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
# Open http://localhost:8000/docs

# Project 2
cd Project_2_cpu_load
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8001
# Open http://localhost:8001/docs
```

### Run with Docker locally

```bash
# Project 1
cd Project_1_storage_load
docker build -t stampvm-local .
docker run -p 8000:8000 stampvm-local

# Project 2
cd Project_2_cpu_load
docker build -t amrlb-local .
docker run -p 8001:8001 amrlb-local
```

### Quick API tests

```bash
# Health checks
curl http://localhost:8000/health
curl http://localhost:8001/health

# Demo runs
curl http://localhost:8000/api/v1/demo
curl http://localhost:8001/api/v1/demo
```

---

## 12. Screenshots Required for Report

Capture these screenshots for your project report and presentation:

1. **AWS Console — ECR repositories** showing both `stampvm-storage-balancer` and `amrlb-cpu-load-balancer` images with tags and push timestamps.

2. **AWS Console — EKS cluster** overview showing cluster name, Kubernetes version, node group, and status Active.

3. **AWS Console — EC2 Load Balancers** showing both NLBs created by the Kubernetes services.

4. **kubectl get nodes** — terminal output showing 3 worker nodes in Ready state.

5. **kubectl get pods -n cloud-algorithms** — showing all 4 pods (2 per service) in Running state.

6. **kubectl get hpa -n cloud-algorithms** — showing both HPAs with current/min/max replicas and CPU targets.

7. **kubectl get svc -n cloud-algorithms** — showing both services with their external LoadBalancer hostnames.

8. **STAMP-VM Swagger UI** (`/docs`) — showing all endpoints with the algorithm description.

9. **STAMP-VM POST /api/v1/simulate** — Swagger UI showing a successful request with JSON response including placement_rows and server_rows.

10. **AMRLB Swagger UI** (`/docs`) — showing all endpoints.

11. **AMRLB POST /api/v1/schedule** — Swagger UI showing a successful response with schedule and metrics.

12. **Grafana Dashboard** — "Cloud Load Balancing Algorithms" dashboard showing API request rate, latency, CPU/memory utilization panels.

13. **Grafana — Pod CPU panel** — showing CPU utilization for all pods.

14. **Grafana — HPA replica count panel** — showing scaling in action (trigger load first).

15. **HPA scaling event** — `kubectl describe hpa stampvm-storage-balancer-hpa -n cloud-algorithms` showing scale-up events.

16. **Prometheus targets page** — `http://<prometheus-url>/targets` showing both algorithm pods as UP.

---

## 13. Live Demo Guide for Faculty

### Step 1 — Show the running cluster

```bash
kubectl get nodes
kubectl get pods -n cloud-algorithms -o wide
kubectl get svc  -n cloud-algorithms
```

Point out: 3 worker nodes, 4 pods (2 per algorithm), 2 LoadBalancer services.

### Step 2 — Access Swagger UI

Open in browser:
- `http://<STAMPVM_LB>/docs` — STAMP-VM Swagger UI
- `http://<AMRLB_LB>/docs` — AMRLB Swagger UI

Explain: FastAPI auto-generates this from the code. No extra configuration needed.

### Step 3 — Trigger algorithm execution via Swagger

**STAMP-VM:**
1. Click `POST /api/v1/simulate` → "Try it out"
2. Use the pre-filled example body (2 nodes, 2 requests)
3. Click Execute
4. Show the response: `placement_rows` (which node each request went to), `server_rows` (final utilization), `execution_time_ms`

**AMRLB:**
1. Click `GET /api/v1/demo` → "Try it out" → Execute
2. Show the response: `schedule` (task-to-VM assignments), `metrics` (makespan, avg_response_time, throughput, load_balance_stddev)

### Step 4 — Show Kubernetes self-healing

```bash
# Delete a pod — Kubernetes will restart it automatically
kubectl delete pod <pod-name> -n cloud-algorithms

# Watch it come back
kubectl get pods -n cloud-algorithms -w
```

### Step 5 — Trigger HPA scaling

```bash
# Generate load using a simple loop (run in a separate terminal)
for i in $(seq 1 200); do
  curl -s http://<STAMPVM_LB>/api/v1/demo > /dev/null &
done

# Watch HPA scale up
kubectl get hpa -n cloud-algorithms -w
```

### Step 6 — Show Grafana dashboards

1. Open `http://<GRAFANA_LB>` → login with admin / CloudProject2024!
2. Navigate to Dashboards → Cloud Algorithms
3. Point out panels: API request rate, P99 latency, pod CPU, HPA replica count
4. Show the algorithm-specific counters: placements, rejections, migrations (STAMP-VM); tasks scheduled (AMRLB)

### Step 7 — Compare algorithm performance

```bash
# Run both demos and compare metrics
curl http://<STAMPVM_LB>/api/v1/demo | python -m json.tool
curl http://<AMRLB_LB>/api/v1/demo  | python -m json.tool
```

Point out for STAMP-VM: `average_storage_utilization_pct`, `average_pressure_score`, `migrations`
Point out for AMRLB: `makespan`, `avg_response_time`, `load_balance_stddev`, `throughput`

---

## 14. Troubleshooting

### Pods stuck in ImagePullBackOff

```bash
kubectl describe pod <pod-name> -n cloud-algorithms
# Check: image name matches ECR URI exactly, ECR repo exists, node has ECR pull permissions
```

### LoadBalancer stuck in Pending

```bash
kubectl describe svc stampvm-storage-balancer -n cloud-algorithms
# Check: AWS Load Balancer Controller is running
kubectl get pods -n kube-system | grep aws-load-balancer
```

### HPA shows "unknown" for CPU metrics

```bash
# Verify metrics-server is running
kubectl get pods -n kube-system | grep metrics-server
kubectl top pods -n cloud-algorithms
```

### Grafana shows "No data"

```bash
# Check Prometheus targets
kubectl port-forward svc/monitoring-kube-prometheus-prometheus 9090:9090 -n monitoring
# Open http://localhost:9090/targets — both algorithm jobs should be UP
```

### Delete everything (cleanup)

```bash
kubectl delete namespace cloud-algorithms
kubectl delete namespace monitoring
eksctl delete cluster --name cloud-algorithms-cluster --region us-east-1
aws ecr delete-repository --repository-name stampvm-storage-balancer --force --region us-east-1
aws ecr delete-repository --repository-name amrlb-cpu-load-balancer --force --region us-east-1
```

---

## Authors

Amrita Vishwa Vidyapeetham — Semester 6 Cloud Computing Project
