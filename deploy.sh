#!/usr/bin/env bash
# =============================================================================
# deploy.sh — Full end-to-end deployment script
# Cloud Computing Semester 6 Project
# Deploys STAMP-VM (storage) and AMRLB (CPU) algorithms to AWS EKS
# =============================================================================
set -euo pipefail

# ── CONFIGURATION — edit these before running ─────────────────────────────────
AWS_ACCOUNT_ID="123456789012"          # Your 12-digit AWS account ID
AWS_REGION="us-east-1"                 # AWS region
EKS_CLUSTER_NAME="cloud-algorithms-cluster"
STAMPVM_REPO="stampvm-storage-balancer"
AMRLB_REPO="amrlb-cpu-load-balancer"
STAMPVM_TAG="latest"
AMRLB_TAG="latest"

# Derived values
ECR_BASE="${AWS_ACCOUNT_ID}.dkr.ecr.${AWS_REGION}.amazonaws.com"
STAMPVM_IMAGE="${ECR_BASE}/${STAMPVM_REPO}:${STAMPVM_TAG}"
AMRLB_IMAGE="${ECR_BASE}/${AMRLB_REPO}:${AMRLB_TAG}"

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
P1_DIR="${SCRIPT_DIR}/Project_1_storage_load"
P2_DIR="${SCRIPT_DIR}/Project_2_cpu_load"
MONITORING_DIR="${SCRIPT_DIR}/monitoring"

echo "================================================================"
echo " Cloud Computing Project — AWS EKS Deployment"
echo " Account : ${AWS_ACCOUNT_ID}"
echo " Region  : ${AWS_REGION}"
echo " Cluster : ${EKS_CLUSTER_NAME}"
echo "================================================================"

# ── STEP 1: Create ECR repositories ──────────────────────────────────────────
echo ""
echo ">>> STEP 1: Creating ECR repositories..."

aws ecr describe-repositories --repository-names "${STAMPVM_REPO}" \
    --region "${AWS_REGION}" > /dev/null 2>&1 || \
aws ecr create-repository \
    --repository-name "${STAMPVM_REPO}" \
    --region "${AWS_REGION}" \
    --image-scanning-configuration scanOnPush=true \
    --image-tag-mutability MUTABLE

aws ecr describe-repositories --repository-names "${AMRLB_REPO}" \
    --region "${AWS_REGION}" > /dev/null 2>&1 || \
aws ecr create-repository \
    --repository-name "${AMRLB_REPO}" \
    --region "${AWS_REGION}" \
    --image-scanning-configuration scanOnPush=true \
    --image-tag-mutability MUTABLE

echo "    ECR repositories ready."

# ── STEP 2: Authenticate Docker to ECR ───────────────────────────────────────
echo ""
echo ">>> STEP 2: Authenticating Docker to ECR..."
aws ecr get-login-password --region "${AWS_REGION}" | \
    docker login --username AWS --password-stdin "${ECR_BASE}"
echo "    Docker authenticated."

# ── STEP 3: Build Docker images ───────────────────────────────────────────────
echo ""
echo ">>> STEP 3: Building Docker images..."

echo "    Building STAMP-VM image..."
docker build -t "${STAMPVM_REPO}:${STAMPVM_TAG}" "${P1_DIR}"
docker tag "${STAMPVM_REPO}:${STAMPVM_TAG}" "${STAMPVM_IMAGE}"

echo "    Building AMRLB image..."
docker build -t "${AMRLB_REPO}:${AMRLB_TAG}" "${P2_DIR}"
docker tag "${AMRLB_REPO}:${AMRLB_TAG}" "${AMRLB_IMAGE}"

echo "    Images built."

# ── STEP 4: Push images to ECR ────────────────────────────────────────────────
echo ""
echo ">>> STEP 4: Pushing images to ECR..."
docker push "${STAMPVM_IMAGE}"
docker push "${AMRLB_IMAGE}"
echo "    Images pushed."

# ── STEP 5: Create EKS cluster (skip if already exists) ──────────────────────
echo ""
echo ">>> STEP 5: Creating EKS cluster (this takes ~15 minutes)..."

if aws eks describe-cluster --name "${EKS_CLUSTER_NAME}" \
    --region "${AWS_REGION}" > /dev/null 2>&1; then
    echo "    Cluster '${EKS_CLUSTER_NAME}' already exists, skipping creation."
else
    eksctl create cluster \
        --name "${EKS_CLUSTER_NAME}" \
        --region "${AWS_REGION}" \
        --nodegroup-name standard-workers \
        --node-type t3.medium \
        --nodes 3 \
        --nodes-min 2 \
        --nodes-max 6 \
        --managed \
        --with-oidc \
        --alb-ingress-access
    echo "    Cluster created."
fi

# ── STEP 6: Configure kubectl ─────────────────────────────────────────────────
echo ""
echo ">>> STEP 6: Configuring kubectl..."
aws eks update-kubeconfig \
    --name "${EKS_CLUSTER_NAME}" \
    --region "${AWS_REGION}"
echo "    kubectl configured."

# ── STEP 7: Install AWS Load Balancer Controller ──────────────────────────────
echo ""
echo ">>> STEP 7: Installing AWS Load Balancer Controller..."

# Add the EKS chart repo
helm repo add eks https://aws.github.io/eks-charts 2>/dev/null || true
helm repo update

# Create IAM service account for the controller
eksctl create iamserviceaccount \
    --cluster="${EKS_CLUSTER_NAME}" \
    --namespace=kube-system \
    --name=aws-load-balancer-controller \
    --role-name "AmazonEKSLoadBalancerControllerRole" \
    --attach-policy-arn=arn:aws:iam::aws:policy/ElasticLoadBalancingFullAccess \
    --approve \
    --region "${AWS_REGION}" 2>/dev/null || echo "    IAM service account may already exist."

helm upgrade --install aws-load-balancer-controller eks/aws-load-balancer-controller \
    -n kube-system \
    --set clusterName="${EKS_CLUSTER_NAME}" \
    --set serviceAccount.create=false \
    --set serviceAccount.name=aws-load-balancer-controller \
    --wait
echo "    AWS Load Balancer Controller installed."

# ── STEP 8: Install metrics-server (required for HPA) ────────────────────────
echo ""
echo ">>> STEP 8: Installing metrics-server..."
kubectl apply -f https://github.com/kubernetes-sigs/metrics-server/releases/latest/download/components.yaml
echo "    metrics-server installed."

# ── STEP 9: Patch image names in deployment manifests ────────────────────────
echo ""
echo ">>> STEP 9: Patching image references in deployment manifests..."

sed -i "s|<AWS_ACCOUNT_ID>.dkr.ecr.<REGION>.amazonaws.com/stampvm-storage-balancer:latest|${STAMPVM_IMAGE}|g" \
    "${P1_DIR}/k8s/deployment.yaml"

sed -i "s|<AWS_ACCOUNT_ID>.dkr.ecr.<REGION>.amazonaws.com/amrlb-cpu-load-balancer:latest|${AMRLB_IMAGE}|g" \
    "${P2_DIR}/k8s/deployment.yaml"

echo "    Manifests patched."

# ── STEP 10: Deploy Kubernetes resources ─────────────────────────────────────
echo ""
echo ">>> STEP 10: Deploying Kubernetes resources..."

# Namespace (shared — apply once)
kubectl apply -f "${P1_DIR}/k8s/namespace.yaml"

# Project 1 — STAMP-VM
kubectl apply -f "${P1_DIR}/k8s/configmap.yaml"
kubectl apply -f "${P1_DIR}/k8s/deployment.yaml"
kubectl apply -f "${P1_DIR}/k8s/service.yaml"
kubectl apply -f "${P1_DIR}/k8s/hpa.yaml"

# Project 2 — AMRLB
kubectl apply -f "${P2_DIR}/k8s/configmap.yaml"
kubectl apply -f "${P2_DIR}/k8s/deployment.yaml"
kubectl apply -f "${P2_DIR}/k8s/service.yaml"
kubectl apply -f "${P2_DIR}/k8s/hpa.yaml"

echo "    Kubernetes resources deployed."

# ── STEP 11: Install Prometheus + Grafana via Helm ───────────────────────────
echo ""
echo ">>> STEP 11: Installing Prometheus + Grafana (kube-prometheus-stack)..."

helm repo add prometheus-community https://prometheus-community.github.io/helm-charts 2>/dev/null || true
helm repo update

kubectl create namespace monitoring 2>/dev/null || echo "    Namespace 'monitoring' already exists."

# Apply Grafana dashboard ConfigMap
kubectl apply -f "${MONITORING_DIR}/grafana-dashboard-configmap.yaml"

helm upgrade --install monitoring prometheus-community/kube-prometheus-stack \
    --namespace monitoring \
    -f "${MONITORING_DIR}/prometheus-values.yaml" \
    --wait --timeout 10m

echo "    Prometheus + Grafana installed."

# ── STEP 12: Wait for pods to be ready ───────────────────────────────────────
echo ""
echo ">>> STEP 12: Waiting for pods to be ready..."
kubectl rollout status deployment/stampvm-storage-balancer -n cloud-algorithms --timeout=120s
kubectl rollout status deployment/amrlb-cpu-load-balancer  -n cloud-algorithms --timeout=120s
echo "    All pods ready."

# ── STEP 13: Print service endpoints ─────────────────────────────────────────
echo ""
echo ">>> STEP 13: Fetching service endpoints..."
echo ""
echo "    Waiting for LoadBalancer IPs (may take 2-3 minutes)..."
sleep 30

STAMPVM_LB=$(kubectl get svc stampvm-storage-balancer -n cloud-algorithms \
    -o jsonpath='{.status.loadBalancer.ingress[0].hostname}' 2>/dev/null || echo "pending")
AMRLB_LB=$(kubectl get svc amrlb-cpu-load-balancer -n cloud-algorithms \
    -o jsonpath='{.status.loadBalancer.ingress[0].hostname}' 2>/dev/null || echo "pending")
GRAFANA_LB=$(kubectl get svc monitoring-grafana -n monitoring \
    -o jsonpath='{.status.loadBalancer.ingress[0].hostname}' 2>/dev/null || echo "pending")

echo "================================================================"
echo " DEPLOYMENT COMPLETE"
echo "================================================================"
echo ""
echo " STAMP-VM Storage Balancer:"
echo "   Swagger UI : http://${STAMPVM_LB}/docs"
echo "   Health     : http://${STAMPVM_LB}/health"
echo "   Demo       : http://${STAMPVM_LB}/api/v1/demo"
echo "   Metrics    : http://${STAMPVM_LB}/metrics"
echo ""
echo " AMRLB CPU Load Balancer:"
echo "   Swagger UI : http://${AMRLB_LB}/docs"
echo "   Health     : http://${AMRLB_LB}/health"
echo "   Demo       : http://${AMRLB_LB}/api/v1/demo"
echo "   Metrics    : http://${AMRLB_LB}/metrics"
echo ""
echo " Grafana Dashboard:"
echo "   URL        : http://${GRAFANA_LB}"
echo "   Username   : admin"
echo "   Password   : CloudProject2024!"
echo ""
echo " Useful kubectl commands:"
echo "   kubectl get pods -n cloud-algorithms"
echo "   kubectl get hpa  -n cloud-algorithms"
echo "   kubectl get svc  -n cloud-algorithms"
echo "   kubectl logs -l app=stampvm-storage-balancer -n cloud-algorithms"
echo "   kubectl logs -l app=amrlb-cpu-load-balancer  -n cloud-algorithms"
echo "================================================================"
