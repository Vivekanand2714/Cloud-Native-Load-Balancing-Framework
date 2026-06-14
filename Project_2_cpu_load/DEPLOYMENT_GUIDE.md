# AMRLB – Complete Deployment Guide
## Kubernetes on AWS EKS

---

## What Gets Deployed

```
Your PC
  └── Docker image (FastAPI + AMRLB algorithm)
        └── pushed to AWS ECR (container registry)
              └── pulled by AWS EKS (Kubernetes cluster)
                    ├── 3 Pods running your algorithm
                    ├── AWS Network Load Balancer (public URL)
                    ├── HPA (auto-scales 2–10 pods on CPU/memory)
                    └── Prometheus (scrapes /metrics from every pod)
```

---

## Prerequisites – Install These First

### 1. AWS CLI
Download: https://aws.amazon.com/cli/

After installing, configure your credentials:
```powershell
aws configure
```
Enter:
- AWS Access Key ID
- AWS Secret Access Key
- Default region: `us-east-1`
- Output format: `json`

### 2. eksctl
Download the Windows binary from: https://eksctl.io/installation/

Place `eksctl.exe` somewhere on your PATH (e.g. `C:\Windows\System32\`).

Verify:
```powershell
eksctl version
```

### 3. kubectl
Download: https://kubernetes.io/docs/tasks/tools/install-kubectl-windows/

Verify:
```powershell
kubectl version --client
```

### 4. Docker Desktop
Download: https://www.docker.com/products/docker-desktop/

Make sure Docker Desktop is **running** before you deploy.

---

## Deployment – One Script Does Everything

Open PowerShell in the `Project_2_cpu_load` folder and run:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\deploy.ps1
```

The script does these 7 steps automatically:

| Step | What happens |
|------|-------------|
| 1 | Reads your AWS account ID |
| 2 | Creates an ECR repository called `amrlb-app` |
| 3 | Builds the Docker image and pushes it to ECR |
| 4 | Patches `k8s/deployment.yaml` with the real ECR image URI |
| 5 | Creates the EKS cluster `amrlb-cluster` (takes ~15 min) |
| 6 | Applies all Kubernetes manifests |
| 7 | Waits for pods and prints the public URL |

---

## Manual Step-by-Step (if you prefer)

### Step 1 – Build the Docker image
```powershell
# Run from Project_2_cpu_load folder
docker build -t amrlb-app:latest -f docker/Dockerfile .
```

### Step 2 – Push to ECR
```powershell
# Get your account ID
$ACCOUNT = (aws sts get-caller-identity --query Account --output text).Trim()
$REGION  = "us-east-1"
$ECR     = "$ACCOUNT.dkr.ecr.$REGION.amazonaws.com/amrlb-app"

# Create the repository
aws ecr create-repository --repository-name amrlb-app --region $REGION

# Login and push
aws ecr get-login-password --region $REGION |
    docker login --username AWS --password-stdin "$ACCOUNT.dkr.ecr.$REGION.amazonaws.com"

docker tag  amrlb-app:latest "${ECR}:latest"
docker push "${ECR}:latest"
```

### Step 3 – Create EKS cluster
```powershell
eksctl create cluster `
    --name           amrlb-cluster `
    --region         us-east-1 `
    --nodegroup-name standard-workers `
    --node-type      t3.medium `
    --nodes          3 `
    --nodes-min      2 `
    --nodes-max      5 `
    --managed
```

### Step 4 – Update kubeconfig
```powershell
aws eks update-kubeconfig --name amrlb-cluster --region us-east-1
```

### Step 5 – Edit deployment.yaml
Open `k8s/deployment.yaml` and replace:
```
image: REPLACE_WITH_ECR_IMAGE_URI
```
with your actual ECR URI, e.g.:
```
image: 123456789.dkr.ecr.us-east-1.amazonaws.com/amrlb-app:latest
```

### Step 6 – Apply manifests
```powershell
kubectl apply -f k8s/namespace.yaml
kubectl apply -f k8s/deployment.yaml
kubectl apply -f k8s/service.yaml
kubectl apply -f k8s/hpa.yaml
kubectl apply -f monitoring/prometheus.yaml
```

### Step 7 – Get the public URL
```powershell
kubectl get svc amrlb-service -n amrlb
```
Look for the `EXTERNAL-IP` column. It will be an AWS hostname like:
```
abc123.elb.us-east-1.amazonaws.com
```

---

## Verify the Deployment

```powershell
# Check pods are running
kubectl get pods -n amrlb

# Check the service and external IP
kubectl get svc -n amrlb

# Check HPA status
kubectl get hpa -n amrlb

# View pod logs
kubectl logs -l app=amrlb -n amrlb --tail=50
```

---

## API Endpoints

Once deployed, replace `<LB_URL>` with your LoadBalancer hostname:

| Endpoint | Method | Description |
|----------|--------|-------------|
| `http://<LB_URL>/health` | GET | Liveness check – returns `{"status":"ok"}` |
| `http://<LB_URL>/docs` | GET | Interactive Swagger UI |
| `http://<LB_URL>/vms` | GET | List the 5 default VMs |
| `http://<LB_URL>/schedule/default` | GET | Run AMRLB on 60 synthetic tasks |
| `http://<LB_URL>/schedule/default?num_tasks=30&seed=42` | GET | Custom task count |
| `http://<LB_URL>/schedule` | POST | Run AMRLB on your own task list |
| `http://<LB_URL>/metrics` | GET | Prometheus metrics |

### Example: call the default schedule endpoint
```powershell
$LB = "abc123.elb.us-east-1.amazonaws.com"
Invoke-RestMethod "http://$LB/schedule/default?num_tasks=60&seed=11"
```

### Example: POST a custom workload
```powershell
$body = @{
    tasks = @(
        @{ task_id=1; length_mi=50000; arrival_time=0.0; bandwidth_mb=200; ram_requirement_mb=512; cpu_requirement=1 }
        @{ task_id=2; length_mi=80000; arrival_time=1.5; bandwidth_mb=300; ram_requirement_mb=256; cpu_requirement=2 }
    )
} | ConvertTo-Json -Depth 5

Invoke-RestMethod -Method POST -Uri "http://$LB/schedule" `
    -ContentType "application/json" -Body $body
```

---

## Monitoring with Prometheus + Grafana

### Access Prometheus (port-forward to your laptop)
```powershell
kubectl port-forward svc/prometheus -n amrlb 9090:9090
# Open: http://localhost:9090
```

### Install Grafana (optional)
```powershell
kubectl apply -f https://raw.githubusercontent.com/grafana/grafana/main/deploy/kubernetes/grafana.yaml
kubectl port-forward svc/grafana -n default 3000:3000
# Open: http://localhost:3000  (admin / admin)
# Import: monitoring/grafana-dashboard.json
```

---

## Load Testing with JMeter

1. Download Apache JMeter: https://jmeter.apache.org/download_jmeter.cgi
2. Open `jmeter/load_test_plan.jmx`
3. In the **User Defined Variables** section, set `SERVER_HOST` to your LoadBalancer hostname
4. Click **Run**

The plan includes:
- **Steady load**: 50 concurrent users, 5-minute ramp, 10 loops
- **Spike load**: 200 users, 10-second ramp, 3 loops

---

## Teardown (to avoid AWS charges)

```powershell
# Delete all Kubernetes resources
kubectl delete namespace amrlb

# Delete the EKS cluster
eksctl delete cluster --name amrlb-cluster --region us-east-1

# Delete the ECR repository
aws ecr delete-repository --repository-name amrlb-app --region us-east-1 --force
```

---

## Project File Structure

```
Project_2_cpu_load/
│
├── app/
│   ├── main.py              ← FastAPI app (5 endpoints)
│   ├── scheduler.py         ← bridges API → AMRLB algorithm
│   └── requirements.txt     ← fastapi, uvicorn, prometheus-instrumentator
│
├── docker/
│   └── Dockerfile           ← multi-stage build, non-root user
│
├── k8s/
│   ├── namespace.yaml       ← namespace: amrlb
│   ├── deployment.yaml      ← 3 replicas, rolling update, health probes
│   ├── service.yaml         ← AWS NLB LoadBalancer on port 80
│   └── hpa.yaml             ← auto-scale 2–10 pods (CPU 60%, RAM 70%)
│
├── monitoring/
│   ├── prometheus.yaml      ← Prometheus + RBAC + pod discovery
│   └── grafana-dashboard.json
│
├── jmeter/
│   └── load_test_plan.jmx   ← steady + spike load test
│
├── My Project/
│   └── project_algorithm.py ← AMRLB algorithm (your implementation)
│
├── paper_algorithms/        ← paper1–6 implementations
│
├── deploy.ps1               ← ONE-CLICK Windows deployment script
├── deploy.sh                ← ONE-CLICK Linux/Mac deployment script
└── DEPLOYMENT_GUIDE.md      ← this file
```
