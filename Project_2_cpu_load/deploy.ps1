# =============================================================================
# deploy.ps1  –  AMRLB full deployment to AWS EKS  (ap-south-1)
#
# Run from the Project_2_cpu_load folder:
#   Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
#   .\deploy.ps1
#
# Prerequisites:
#   1. AWS CLI   – aws configure  (Access Key, Secret, region = ap-south-1)
#   2. eksctl    – https://eksctl.io/installation/
#   3. kubectl   – https://kubernetes.io/docs/tasks/tools/install-kubectl-windows/
#   4. Docker Desktop (must be running)
# =============================================================================

$ErrorActionPreference = "Stop"

# ── Config ────────────────────────────────────────────────────────────────────
$REGION       = "ap-south-1"
$CLUSTER      = "amrlb-cluster"
$APP          = "amrlb-app"
$NAMESPACE    = "amrlb"
# ─────────────────────────────────────────────────────────────────────────────

function Banner($msg) {
    Write-Host ""
    Write-Host "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━" -ForegroundColor Cyan
    Write-Host "  $msg" -ForegroundColor Cyan
    Write-Host "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━" -ForegroundColor Cyan
}

function Step($n, $msg) { Write-Host "`n[$n] $msg" -ForegroundColor Yellow }
function OK($msg)        { Write-Host "    ✔ $msg"  -ForegroundColor Green  }
function Info($msg)      { Write-Host "    → $msg"  -ForegroundColor White  }

Banner "AMRLB – AWS EKS Deployment  (ap-south-1)"

# ── Step 1: AWS account ───────────────────────────────────────────────────────
Step "1/8" "Fetching AWS account ID..."
$ACCOUNT = (aws sts get-caller-identity --query Account --output text).Trim()
$ECR     = "$ACCOUNT.dkr.ecr.$REGION.amazonaws.com/$APP"
OK "Account : $ACCOUNT"
OK "ECR URI : $ECR"

# ── Step 2: ECR repository ────────────────────────────────────────────────────
Step "2/8" "Creating ECR repository '$APP'..."
$exists = aws ecr describe-repositories --repository-names $APP --region $REGION 2>$null
if (-not $exists) {
    aws ecr create-repository `
        --repository-name $APP `
        --region $REGION `
        --image-scanning-configuration scanOnPush=true | Out-Null
    OK "Repository created."
} else {
    OK "Repository already exists – skipping."
}

# ── Step 3: Docker build + push ───────────────────────────────────────────────
Step "3/8" "Building Docker image..."
docker build -t "${APP}:latest" -f docker/Dockerfile .
OK "Image built."

Info "Logging in to ECR..."
aws ecr get-login-password --region $REGION |
    docker login --username AWS --password-stdin "$ACCOUNT.dkr.ecr.$REGION.amazonaws.com"

docker tag  "${APP}:latest" "${ECR}:latest"
docker push "${ECR}:latest"
OK "Image pushed → $ECR:latest"

# ── Step 4: Patch deployment.yaml ────────────────────────────────────────────
Step "4/8" "Patching k8s/deployment.yaml with ECR image URI..."
$file = "k8s\deployment.yaml"
(Get-Content $file) -replace "REPLACE_WITH_ECR_IMAGE_URI", "${ECR}:latest" |
    Set-Content $file
OK "deployment.yaml updated."

# ── Step 5: EKS cluster ───────────────────────────────────────────────────────
Step "5/8" "Creating EKS cluster '$CLUSTER' in $REGION  (≈15 min)..."
$clusterExists = eksctl get cluster --name $CLUSTER --region $REGION 2>$null
if ($clusterExists) {
    OK "Cluster already exists – skipping creation."
} else {
    eksctl create cluster `
        --name           $CLUSTER `
        --region         $REGION `
        --nodegroup-name workers `
        --node-type      t3.medium `
        --nodes          3 `
        --nodes-min      2 `
        --nodes-max      5 `
        --managed
    OK "Cluster created."
}

Info "Updating kubeconfig..."
aws eks update-kubeconfig --name $CLUSTER --region $REGION
OK "kubectl now points to $CLUSTER"

# ── Step 6: Apply Kubernetes manifests ────────────────────────────────────────
Step "6/8" "Applying Kubernetes manifests..."
kubectl apply -f k8s/namespace.yaml
kubectl apply -f k8s/configmap.yaml
kubectl apply -f k8s/deployment.yaml
kubectl apply -f k8s/service.yaml
kubectl apply -f k8s/hpa.yaml
OK "App manifests applied."

kubectl apply -f monitoring/prometheus.yaml
kubectl apply -f monitoring/grafana.yaml
OK "Monitoring manifests applied."

# ── Step 7: Wait for rollout ──────────────────────────────────────────────────
Step "7/8" "Waiting for pods to become ready..."
kubectl rollout status deployment/amrlb-deployment -n $NAMESPACE --timeout=300s
OK "Deployment rolled out."

# ── Step 8: Get public URLs ───────────────────────────────────────────────────
Step "8/8" "Waiting for AWS to assign LoadBalancer hostnames (up to 3 min)..."

$APP_URL     = ""
$GRAFANA_URL = ""

for ($i = 0; $i -lt 36; $i++) {
    Start-Sleep -Seconds 5
    if (-not $APP_URL) {
        $APP_URL = kubectl get svc amrlb-service -n $NAMESPACE `
            -o jsonpath='{.status.loadBalancer.ingress[0].hostname}' 2>$null
    }
    if (-not $GRAFANA_URL) {
        $GRAFANA_URL = kubectl get svc grafana -n $NAMESPACE `
            -o jsonpath='{.status.loadBalancer.ingress[0].hostname}' 2>$null
    }
    if ($APP_URL -and $GRAFANA_URL) { break }
    Write-Host "    waiting..." -ForegroundColor DarkGray
}

Banner "Deployment Complete!"
Write-Host ""
Write-Host "  ┌─────────────────────────────────────────────────────────────┐"
Write-Host "  │  AMRLB API                                                  │"
Write-Host "  │  Home     : http://$APP_URL"
Write-Host "  │  Swagger  : http://$APP_URL/docs      ← test here"
Write-Host "  │  ReDoc    : http://$APP_URL/redoc"
Write-Host "  │  Health   : http://$APP_URL/health"
Write-Host "  │  Schedule : http://$APP_URL/schedule/default"
Write-Host "  ├─────────────────────────────────────────────────────────────┤"
Write-Host "  │  Grafana Dashboard                                          │"
Write-Host "  │  URL      : http://$GRAFANA_URL       ← monitor here"
Write-Host "  │  Login    : admin / amrlb2024"
Write-Host "  └─────────────────────────────────────────────────────────────┘"
Write-Host ""
Write-Host "Useful kubectl commands:" -ForegroundColor Cyan
Write-Host "  kubectl get pods -n amrlb"
Write-Host "  kubectl get svc  -n amrlb"
Write-Host "  kubectl get hpa  -n amrlb"
Write-Host "  kubectl logs -l app=amrlb -n amrlb --tail=50"
Write-Host ""
Write-Host "To teardown (avoid AWS charges):" -ForegroundColor Red
Write-Host "  kubectl delete namespace amrlb"
Write-Host "  eksctl delete cluster --name $CLUSTER --region $REGION"
Write-Host "  aws ecr delete-repository --repository-name $APP --region $REGION --force"
Write-Host ""
