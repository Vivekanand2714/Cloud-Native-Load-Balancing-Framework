#!/usr/bin/env bash
# =============================================================================
# deploy_aws_eks.sh
# Builds the Docker image, pushes to ECR, and deploys to AWS EKS.
#
# Prerequisites:
#   - AWS CLI configured (aws configure)
#   - eksctl installed
#   - kubectl installed
#   - Docker installed and running
#
# Usage:
#   chmod +x deploy/deploy_aws_eks.sh
#   ./deploy/deploy_aws_eks.sh
# =============================================================================
set -euo pipefail

# ── Configuration — edit these before running ─────────────────────────────────
AWS_REGION="us-east-1"
AWS_ACCOUNT_ID=$(aws sts get-caller-identity --query Account --output text)
ECR_REPO="stamp-vm-balancer"
IMAGE_TAG="1.0.0"
CLUSTER_NAME="stampvm-cluster"
NODE_TYPE="t3.medium"
NODE_COUNT=3

ECR_URI="${AWS_ACCOUNT_ID}.dkr.ecr.${AWS_REGION}.amazonaws.com/${ECR_REPO}"

echo "==> [1/6] Creating ECR repository (if not exists)"
aws ecr describe-repositories --repository-names "${ECR_REPO}" --region "${AWS_REGION}" \
  || aws ecr create-repository --repository-name "${ECR_REPO}" --region "${AWS_REGION}"

echo "==> [2/6] Authenticating Docker to ECR"
aws ecr get-login-password --region "${AWS_REGION}" \
  | docker login --username AWS --password-stdin "${AWS_ACCOUNT_ID}.dkr.ecr.${AWS_REGION}.amazonaws.com"

echo "==> [3/6] Building Docker image"
docker build -t "${ECR_REPO}:${IMAGE_TAG}" .

echo "==> [4/6] Tagging and pushing image to ECR"
docker tag "${ECR_REPO}:${IMAGE_TAG}" "${ECR_URI}:${IMAGE_TAG}"
docker push "${ECR_URI}:${IMAGE_TAG}"

echo "==> [5/6] Creating EKS cluster (this takes ~15 minutes)"
eksctl create cluster \
  --name "${CLUSTER_NAME}" \
  --region "${AWS_REGION}" \
  --nodegroup-name standard-workers \
  --node-type "${NODE_TYPE}" \
  --nodes "${NODE_COUNT}" \
  --nodes-min 2 \
  --nodes-max 10 \
  --managed

echo "==> [6/6] Deploying Kubernetes manifests"
# Patch the deployment image with the real ECR URI
sed -i "s|<YOUR_ECR_REPO>|${ECR_URI}|g" k8s/deployment.yaml

kubectl apply -f k8s/namespace.yaml
kubectl apply -f k8s/configmap.yaml
kubectl apply -f k8s/deployment.yaml
kubectl apply -f k8s/service.yaml
kubectl apply -f k8s/hpa.yaml

echo ""
echo "==> Waiting for deployment to be ready..."
kubectl rollout status deployment/stampvm-balancer -n stampvm

echo ""
echo "==> Service external endpoint:"
kubectl get svc stampvm-service -n stampvm

echo ""
echo "✅  Deployment complete."
echo "    Update load_testing/jmeter_test_plan.jmx HOST variable with the NLB DNS above."
