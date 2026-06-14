# Kubernetes-Based Load Balancing System Using Proposed Algorithm on AWS

## Project Overview

This project presents a cloud-based load balancing system deployed using Kubernetes and AWS cloud infrastructure. The system implements a custom proposed load balancing algorithm (**AMRLB – Adaptive Multi-Resource Load Balancing**) and compares its performance with existing algorithms presented in research papers.

The objective is to evaluate the efficiency of the proposed algorithm in handling distributed workloads within a Kubernetes-managed cloud environment. Experimental analysis is performed by comparing the proposed method against multiple existing load balancing techniques from previously published research works.

---

## Problem Statement

Traditional load balancing algorithms often face challenges such as:

- Uneven resource utilization
- Increased response time
- Higher latency during peak traffic
- Poor scalability in distributed environments

To address these limitations, this project introduces **AMRLB** — a custom load balancing algorithm designed to improve workload distribution and system performance in Kubernetes-based cloud deployments.

---

## Objectives

- Deploy distributed applications using Kubernetes on AWS
- Implement the proposed custom load balancing algorithm (AMRLB)
- Study and analyze existing research papers
- Compare the proposed algorithm with existing approaches
- Evaluate performance using cloud-based experimentation

---

## Technologies Used

| Technology        | Purpose                        |
|-------------------|-------------------------------|
| AWS EC2 / AWS EKS | Cloud Infrastructure           |
| Kubernetes        | Container Orchestration        |
| Docker            | Containerization               |
| Python / FastAPI  | Backend Application            |
| Prometheus        | Monitoring                     |
| Grafana           | Visualization                  |
| Apache JMeter     | Load Testing                   |

---

## System Architecture

```
Client Requests
       ↓
AWS Cloud Infrastructure (EC2 / EKS)
       ↓
Kubernetes Cluster
       ↓
Load Balancer (Kubernetes Service)
       ↓
AMRLB – Proposed Load Balancing Algorithm
       ↓
Application Pods / Worker Nodes
```

---

## Project Structure

```
Project_2_cpu_load/
│
├── app/                          # FastAPI backend application
│   ├── main.py                   # API entry point
│   ├── scheduler.py              # AMRLB algorithm exposed as service
│   └── requirements.txt          # Python dependencies
│
├── docker/
│   └── Dockerfile                # Docker image definition
│
├── k8s/                          # Kubernetes manifests
│   ├── deployment.yaml           # App deployment
│   ├── service.yaml              # LoadBalancer service
│   ├── hpa.yaml                  # Horizontal Pod Autoscaler
│   └── namespace.yaml            # Namespace definition
│
├── monitoring/
│   ├── prometheus.yaml           # Prometheus config
│   └── grafana-dashboard.json    # Grafana dashboard
│
├── jmeter/
│   └── load_test_plan.jmx        # JMeter load test plan
│
├── My Project/                   # Core algorithm and comparison
│   ├── project_algorithm.py      # AMRLB algorithm implementation
│   ├── compare_with_papers.py    # Comparison runner
│   └── project_vs_papers_comparison.xlsx
│
├── paper_algorithms/             # Paper algorithm implementations
│   ├── core.py                   # Shared simulation utilities
│   ├── paper1.py                 # Dynamic LB (paper 1)
│   ├── paper2.py                 # Dynamic Load Management (paper 2)
│   ├── paper4.py                 # Dynamic Method LB (paper 4)
│   ├── paper5.py                 # SBDLB Score-Based (paper 5)
│   └── paper6.py                 # Demand-Responsive LB (paper 6)
│
├── paper_inputs/                 # Sample inputs per paper
├── definitions.txt               # Metric definitions
├── papers.txt                    # Paper algorithm summaries
└── PAPER_IMPLEMENTATION_NOTES.md
```

---

## Proposed Algorithm – AMRLB

**Adaptive Multi-Resource Load Balancing** works in two stages:

### Stage 1 – Resource-Aware Initial Assignment
For each incoming task (sorted by arrival time, then by descending length):
- Score each VM using:
  - Predicted completion time
  - Queue pressure (number of tasks already assigned)
  - CPU fit penalty
  - RAM fit penalty
  - Bandwidth fit penalty
  - VM processing speed bonus
- Assign the task to the VM with the lowest score
- Skip VMs that cannot satisfy CPU or RAM requirements

### Stage 2 – Rebalance Pass (up to 10 iterations)
- Identify the bottleneck VM (highest finish time)
- Identify the underloaded VM (lowest finish time)
- Try migrating the last task from bottleneck → underloaded
- Accept the migration only if:
  - Makespan improves
  - Average response time does not degrade by more than 2%
- Stop when no beneficial migration is found

---

## Comparison Papers

| Paper | Algorithm |
|-------|-----------|
| Paper 1 | Dynamic Load Balancing – Sort + Threshold Migration |
| Paper 2 | Dynamic Load Management – Least Loaded VM with Queue |
| Paper 4 | Dynamic Method – Node + Data Center Counter Selection |
| Paper 5 | SBDLB – Score-Based Dynamic Load Balancer |
| Paper 6 | Demand-Responsive – Poisson + Game Theory Assignment |

---

## Running the Simulation

### Run only the proposed algorithm
```powershell
python "My Project\project_algorithm.py"
```

### Run comparison against all papers
```powershell
python "My Project\compare_with_papers.py"
```

Output: `My Project/project_vs_papers_comparison.xlsx`

### Run individual paper algorithms
```powershell
python run_paper_algorithm.py --paper paper1 --preview
python run_paper_algorithm.py --paper paper2 --preview
python run_paper_algorithm.py --paper paper4 --preview
python run_paper_algorithm.py --paper paper5 --preview
python run_paper_algorithm.py --paper paper6 --preview
```

---

## Deployment on AWS with Kubernetes

### Prerequisites
- AWS CLI configured
- `kubectl` installed
- `eksctl` installed
- Docker installed

### Step 1 – Build and Push Docker Image
```bash
docker build -t amrlb-app -f docker/Dockerfile .
docker tag amrlb-app:latest <your-ecr-repo>/amrlb-app:latest
docker push <your-ecr-repo>/amrlb-app:latest
```

### Step 2 – Create EKS Cluster
```bash
eksctl create cluster \
  --name amrlb-cluster \
  --region us-east-1 \
  --nodegroup-name standard-workers \
  --node-type t3.medium \
  --nodes 3
```

### Step 3 – Deploy to Kubernetes
```bash
kubectl apply -f k8s/namespace.yaml
kubectl apply -f k8s/deployment.yaml
kubectl apply -f k8s/service.yaml
kubectl apply -f k8s/hpa.yaml
```

### Step 4 – Deploy Monitoring
```bash
kubectl apply -f monitoring/prometheus.yaml
```

### Step 5 – Run Load Tests
Open Apache JMeter and load `jmeter/load_test_plan.jmx`, then run against the LoadBalancer external IP.

---

## Performance Metrics

| Metric | Description | Better When |
|--------|-------------|-------------|
| makespan | Total time to finish all tasks | Lower |
| avg_response_time | Avg time from arrival to completion | Lower |
| avg_waiting_time | Avg time a task waits before starting | Lower |
| avg_execution_time | Avg actual running time on VM | Lower |
| throughput | Tasks completed per unit time | Higher |
| avg_utilization | Avg VM resource usage | Higher |
| load_balance_stddev | Evenness of load distribution | Lower |
| migration_overhead | Extra time from task migrations | Lower |

---

## Results

Run `compare_with_papers.py` to generate the full comparison Excel file.
The AMRLB algorithm is expected to outperform baseline paper algorithms in:
- Makespan (due to the rebalance pass)
- Load balance standard deviation (due to resource-aware scoring)
- Average utilization (due to multi-resource fit scoring)
