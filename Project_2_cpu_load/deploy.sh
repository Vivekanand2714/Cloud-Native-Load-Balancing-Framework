#!/usr/bin/env bash
# =============================================================================
# deploy.sh  –  Full deployment of AMRLB on AWS EKS
#
# What this script does (in order):
#   1. Creates an ECR repository and pushes the Docker image
#   2. Creates an EKS cluster (3 t3.medium nodes)
#   3. Applies all Kubernetes manifests
#   4. Waits for pods to be ready
#   5. Prints the public LoadBalancer URL
#
# Prerequisites (must be installed and configured before running):
#   - AWS CLI  (aws configure  →  set your Access Key, Secret, Region)
#   - eksctl   (https://eksctl.io)
#   - kubectl  (https://kubernetes.io/docs/tasks/tools)
#   - Docker   (running locally)
#
# Usage:
#   chmod +x deploy.sh
#   ./deploy.sh
# =============================================================================

set -euo pipefail

# ── Configuration – edit these three values ──────────────────────────────────
AWS_REGION="us-east-1"
CLUSTER_NAME="amrlb-cluster"
APP_NAME="amrlb-app"
# ─────────────────────────────────────────────────────────────────────────────

echo ""
echo "============================================================"
echo "  AMRLB  –  AWS EKS Deployment"
echo "============================================================"
echo ""

# ── Step 1: Get AWS account ID ───────────────────────────────────────────────
echo "[1/7] Fetching AWS account ID..."
AWS_ACCOUNT_ID=$(aws sts get-caller-identity --query Account --output text)
ECR_REPO="${AWS_ACCOUNT_ID}.dkr.ecr.${AWS_REGION}.amazonaws.com/${APP_NAME}"
echo "      Account : ${AWS_ACCOUNT_ID}"
echo "      ECR URI : ${ECR_REPO}"

# ── Step 2: Create ECR repository (skip if it already exists) ────────────────
echo ""
echo "[2/7] Creating ECR repository..."
aws ecr describe-repositories --repository-names "${APP_NAME}" \
    --region "${AWS_REGION}" > /dev/null 2>&1 \
  || aws ecr create-repository \
       --repository-name "${APP_NAME}" \
       --region "${AWS_REGION}" \
       --image-scanning-configuration scanOnPush=true \
       --output table

# ── Step 3: Build and push Docker image ──────────────────────────────────────
echo ""
echo "[3/7] Building Docker image..."
# Build from the repo root so COPY paths in the Dockerfile resolve correctly
docker build \
  -t "${APP_NAME}:latest" \
  -f docker/Dockerfile \
  .

echo "      Tagging and pushing to ECR..."
aws ecr get-login-password --region "${AWS_REGION}" \
  | docker login --username AWS --password-stdin \
      "${AWS_ACCOUNT_ID}.dkr.ecr.${AWS_REGION}.amazonaws.com"

docker tag  "${APP_NAME}:latest" "${ECR_REPO}:latest"
docker push "${ECR_REPO}:latest"
echo "      Image pushed: ${ECR_REPO}:latest"

# ── Step 4: Patch the deployment manifest with the real ECR image URI ─────────
echo ""
echo "[4/7] Patching k8s/deployment.yaml with ECR image URI..."
sed -i "s|REPLACE_WITH_ECR_IMAGE_URI|${ECR_REPO}:latest|g" k8s/deployment.yaml
echo "      Done."

# ── Step 5: Create EKS cluster ───────────────────────────────────────────────
echo ""
echo "[5/7] Creating EKS cluster '${CLUSTER_NAME}' (this takes ~15 minutes)..."
if eksctl get cluster --name "${CLUSTER_NAME}" --region "${AWS_REGION}" > /dev/null 2>&1; then
  echo "      Cluster already exists – skipping creation."
else
  eksctl create cluster \
    --name           "${CLUSTER_NAME}" \
    --region         "${AWS_REGION}" \
    --nodegroup-name standard-workers \
    --node-type      t3.medium \
    --nodes          3 \
    --nodes-min      2 \
    --nodes-max      5 \
    --managed
fi

# Make sure kubectl is pointing at the new cluster
aws eks update-kubeconfig \
  --name   "${CLUSTER_NAME}" \
  --region "${AWS_REGION}"

# ── Step 6: Apply Kubernetes manifests ───────────────────────────────────────
echo ""
echo "[6/7] Applying Kubernetes manifests..."
kubectl apply -f k8s/namespace.yaml
kubectl apply -f k8s/deployment.yaml
kubectl apply -f k8s/service.yaml
kubectl apply -f k8s/hpa.yaml
kubectl apply -f monitoring/prometheus.yaml
echo "      All manifests applied."

# ── Step 7: Wait for pods and print the public URL ───────────────────────────
echo ""
echo "[7/7] Waiting for pods to become ready..."
kubectl rollout status deployment/amrlb-deployment -n amrlb --timeout=300s

echo ""
echo "Waiting for AWS to assign a LoadBalancer hostname (up to 3 min)..."
for i in $(seq 1 36); do
  LB_HOST=$(kubectl get svc amrlb-service -n amrlb \
              -o jsonpath='{.status.loadBalancer.ingress[0].hostname}' 2>/dev/null || true)
  if [ -n "${LB_HOST}" ]; then
    break
  fi
  sleep 5
done

echo ""
echo "============================================================"
echo "  Deployment complete!"
echo "============================================================"
echo ""
echo "  Public URL : http://${LB_HOST}"
echo "  API docs   : http://${LB_HOST}/docs"
echo "  Health     : http://${LB_HOST}/health"
echo "  Schedule   : http://${LB_HOST}/schedule/default"
echo ""
echo "  kubectl get pods -n amrlb"
echo "  kubectl get svc  -n amrlb"
echo "  kubectl get hpa  -n amrlb"
echo ""
