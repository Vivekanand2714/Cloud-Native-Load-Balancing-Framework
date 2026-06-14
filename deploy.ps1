# deploy.ps1 - Full AWS EKS Deployment
# Cloud Computing Semester 6 Project
# Account: 851725594108  |  Region: us-east-1
$ErrorActionPreference = "Continue"

$AWS_ACCOUNT_ID   = "851725594108"
$AWS_REGION       = "us-east-1"
$EKS_CLUSTER_NAME = "cloud-algorithms-cluster"
$STAMPVM_REPO     = "stampvm-storage-balancer"
$AMRLB_REPO       = "amrlb-cpu-load-balancer"
$TAG              = "latest"

$ECR_BASE      = "$AWS_ACCOUNT_ID.dkr.ecr.$AWS_REGION.amazonaws.com"
$STAMPVM_IMAGE = "$ECR_BASE/${STAMPVM_REPO}:$TAG"
$AMRLB_IMAGE   = "$ECR_BASE/${AMRLB_REPO}:$TAG"

$SCRIPT_DIR    = Split-Path -Parent $MyInvocation.MyCommand.Path
$P1_DIR        = "$SCRIPT_DIR\Project_1_storage_load"
$P2_DIR        = "$SCRIPT_DIR\Project_2_cpu_load"
$MON_DIR       = "$SCRIPT_DIR\monitoring"

Write-Host "=== Cloud Computing Project - AWS EKS Deployment ===" -ForegroundColor Cyan
Write-Host "Account : $AWS_ACCOUNT_ID"
Write-Host "Region  : $AWS_REGION"
Write-Host "Cluster : $EKS_CLUSTER_NAME"

# STEP 1: Create ECR repositories
Write-Host "`n[STEP 1] Creating ECR repositories..." -ForegroundColor Yellow
$repos = (aws ecr describe-repositories --region $AWS_REGION --query "repositories[].repositoryName" --output json 2>$null) | ConvertFrom-Json

if ($repos -notcontains $STAMPVM_REPO) {
    aws ecr create-repository --repository-name $STAMPVM_REPO --region $AWS_REGION --image-scanning-configuration scanOnPush=true | Out-Null
    Write-Host "  Created: $STAMPVM_REPO"
} else { Write-Host "  Already exists: $STAMPVM_REPO" }

if ($repos -notcontains $AMRLB_REPO) {
    aws ecr create-repository --repository-name $AMRLB_REPO --region $AWS_REGION --image-scanning-configuration scanOnPush=true | Out-Null
    Write-Host "  Created: $AMRLB_REPO"
} else { Write-Host "  Already exists: $AMRLB_REPO" }

# STEP 2: Authenticate Docker to ECR
Write-Host "`n[STEP 2] Authenticating Docker to ECR..." -ForegroundColor Yellow
aws ecr get-login-password --region $AWS_REGION | docker login --username AWS --password-stdin $ECR_BASE
Write-Host "  Docker authenticated."

# STEP 3: Build Docker images
Write-Host "`n[STEP 3] Building Docker images..." -ForegroundColor Yellow
Write-Host "  Building STAMP-VM..."
docker build -t "${STAMPVM_REPO}:$TAG" $P1_DIR
docker tag "${STAMPVM_REPO}:$TAG" $STAMPVM_IMAGE

Write-Host "  Building AMRLB..."
docker build -t "${AMRLB_REPO}:$TAG" $P2_DIR
docker tag "${AMRLB_REPO}:$TAG" $AMRLB_IMAGE
Write-Host "  Images built."

# STEP 4: Push images to ECR
Write-Host "`n[STEP 4] Pushing images to ECR..." -ForegroundColor Yellow
docker push $STAMPVM_IMAGE
docker push $AMRLB_IMAGE
Write-Host "  Images pushed."

# STEP 5: Create EKS cluster
Write-Host "`n[STEP 5] Checking/creating EKS cluster (first run ~15 min)..." -ForegroundColor Yellow
$clusterExists = $null
try { $clusterExists = aws eks describe-cluster --name $EKS_CLUSTER_NAME --region $AWS_REGION 2>$null } catch {}
if ($clusterExists) {
    Write-Host "  Cluster '$EKS_CLUSTER_NAME' already exists, skipping."
} else {
    eksctl create cluster `
        --name $EKS_CLUSTER_NAME `
        --region $AWS_REGION `
        --nodegroup-name standard-workers `
        --node-type t3.medium `
        --nodes 3 `
        --nodes-min 2 `
        --nodes-max 6 `
        --managed `
        --with-oidc
    Write-Host "  Cluster created."
}

# STEP 6: Configure kubectl
Write-Host "`n[STEP 6] Configuring kubectl..." -ForegroundColor Yellow
aws eks update-kubeconfig --name $EKS_CLUSTER_NAME --region $AWS_REGION
kubectl get nodes
Write-Host "  kubectl configured."

# STEP 7: Install metrics-server
Write-Host "`n[STEP 7] Installing metrics-server..." -ForegroundColor Yellow
kubectl apply -f https://github.com/kubernetes-sigs/metrics-server/releases/latest/download/components.yaml
Write-Host "  metrics-server installed."

# STEP 8: Install AWS Load Balancer Controller
Write-Host "`n[STEP 8] Installing AWS Load Balancer Controller..." -ForegroundColor Yellow
helm repo add eks https://aws.github.io/eks-charts 2>$null
helm repo update

eksctl create iamserviceaccount `
    --cluster=$EKS_CLUSTER_NAME `
    --namespace=kube-system `
    --name=aws-load-balancer-controller `
    --attach-policy-arn=arn:aws:iam::aws:policy/ElasticLoadBalancingFullAccess `
    --approve `
    --region $AWS_REGION 2>$null

helm upgrade --install aws-load-balancer-controller eks/aws-load-balancer-controller `
    -n kube-system `
    --set clusterName=$EKS_CLUSTER_NAME `
    --set serviceAccount.create=false `
    --set serviceAccount.name=aws-load-balancer-controller `
    --wait
Write-Host "  AWS Load Balancer Controller installed."

# STEP 9: Patch image names in deployment manifests
Write-Host "`n[STEP 9] Patching image references in manifests..." -ForegroundColor Yellow
$p1Deploy = "$P1_DIR\k8s\deployment.yaml"
$p2Deploy = "$P2_DIR\k8s\deployment.yaml"
(Get-Content $p1Deploy) -replace '<AWS_ACCOUNT_ID>\.dkr\.ecr\.<REGION>\.amazonaws\.com/stampvm-storage-balancer:latest', $STAMPVM_IMAGE | Set-Content $p1Deploy
(Get-Content $p2Deploy) -replace '<AWS_ACCOUNT_ID>\.dkr\.ecr\.<REGION>\.amazonaws\.com/amrlb-cpu-load-balancer:latest', $AMRLB_IMAGE | Set-Content $p2Deploy
Write-Host "  Manifests patched."

# STEP 10: Deploy Kubernetes resources
Write-Host "`n[STEP 10] Deploying Kubernetes resources..." -ForegroundColor Yellow
kubectl apply -f "$P1_DIR\k8s\namespace.yaml"
kubectl apply -f "$P1_DIR\k8s\configmap.yaml"
kubectl apply -f "$P1_DIR\k8s\deployment.yaml"
kubectl apply -f "$P1_DIR\k8s\service.yaml"
kubectl apply -f "$P1_DIR\k8s\hpa.yaml"
kubectl apply -f "$P2_DIR\k8s\configmap.yaml"
kubectl apply -f "$P2_DIR\k8s\deployment.yaml"
kubectl apply -f "$P2_DIR\k8s\service.yaml"
kubectl apply -f "$P2_DIR\k8s\hpa.yaml"
Write-Host "  Kubernetes resources deployed."

# STEP 11: Install Prometheus + Grafana
Write-Host "`n[STEP 11] Installing Prometheus + Grafana..." -ForegroundColor Yellow
helm repo add prometheus-community https://prometheus-community.github.io/helm-charts 2>$null
helm repo update
kubectl create namespace monitoring 2>$null
kubectl apply -f "$MON_DIR\grafana-dashboard-configmap.yaml"
helm upgrade --install monitoring prometheus-community/kube-prometheus-stack `
    --namespace monitoring `
    -f "$MON_DIR\prometheus-values.yaml" `
    --wait --timeout 10m
Write-Host "  Prometheus + Grafana installed."

# STEP 12: Wait for rollout
Write-Host "`n[STEP 12] Waiting for pods to be ready..." -ForegroundColor Yellow
kubectl rollout status deployment/stampvm-storage-balancer -n cloud-algorithms --timeout=180s
kubectl rollout status deployment/amrlb-cpu-load-balancer  -n cloud-algorithms --timeout=180s
Write-Host "  All pods ready."

# STEP 13: Print URLs
Write-Host "`n[STEP 13] Fetching service endpoints (waiting 60s for LBs)..." -ForegroundColor Yellow
Start-Sleep -Seconds 60

$STAMPVM_LB = kubectl get svc stampvm-storage-balancer -n cloud-algorithms -o jsonpath='{.status.loadBalancer.ingress[0].hostname}' 2>$null
$AMRLB_LB   = kubectl get svc amrlb-cpu-load-balancer  -n cloud-algorithms -o jsonpath='{.status.loadBalancer.ingress[0].hostname}' 2>$null
$GRAFANA_LB = kubectl get svc monitoring-grafana        -n monitoring        -o jsonpath='{.status.loadBalancer.ingress[0].hostname}' 2>$null

Write-Host ""
Write-Host "=== DEPLOYMENT COMPLETE ===" -ForegroundColor Green
Write-Host ""
Write-Host "STAMP-VM Storage Balancer:" -ForegroundColor Cyan
Write-Host "  Swagger UI : http://$STAMPVM_LB/docs"
Write-Host "  Health     : http://$STAMPVM_LB/health"
Write-Host "  Demo API   : http://$STAMPVM_LB/api/v1/demo"
Write-Host ""
Write-Host "AMRLB CPU Load Balancer:" -ForegroundColor Cyan
Write-Host "  Swagger UI : http://$AMRLB_LB/docs"
Write-Host "  Health     : http://$AMRLB_LB/health"
Write-Host "  Demo API   : http://$AMRLB_LB/api/v1/demo"
Write-Host ""
Write-Host "Grafana Dashboard:" -ForegroundColor Cyan
Write-Host "  URL      : http://$GRAFANA_LB"
Write-Host "  Username : admin"
Write-Host "  Password : CloudProject2024!"
Write-Host ""
Write-Host "Useful commands:"
Write-Host "  kubectl get pods -n cloud-algorithms"
Write-Host "  kubectl get hpa  -n cloud-algorithms"
Write-Host "  kubectl get svc  -n cloud-algorithms"
