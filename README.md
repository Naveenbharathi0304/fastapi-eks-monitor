# FastAPI EKS Monitor

A cloud-native FastAPI application deployed on AWS EKS with full CI/CD pipeline, auto-scaling, and Prometheus + Grafana monitoring.

## Architecture

```
Developer → GitHub → GitHub Actions CI/CD → AWS ECR → AWS EKS → ALB → Internet
                                                         ↓
                                              Prometheus + Grafana
```

## Project Structure

```
fastapi-eks-monitor/
├── app/
│   ├── main.py              # FastAPI application
│   ├── requirements.txt     # Python dependencies
│   ├── Dockerfile           # Multi-stage Docker build
│   └── tests/
│       └── test_main.py     # Pytest test suite
├── k8s/
│   ├── deployment.yaml      # K8s Deployment (2 replicas)
│   ├── service.yaml         # LoadBalancer Service
│   └── hpa.yaml             # Horizontal Pod Autoscaler
├── helm/
│   └── values-prometheus.yaml   # Prometheus + Grafana config
├── .github/
│   └── workflows/
│       └── deploy.yml       # CI/CD pipeline
└── README.md
```

## API Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/` | GET | Health check |
| `/health` | GET | Detailed health (K8s probes) |
| `/items` | GET | List items (mock or DynamoDB) |
| `/items/{id}` | GET | Get single item |
| `/stress` | GET | CPU stress test (for HPA demo) |
| `/metrics` | GET | Prometheus metrics |
| `/docs` | GET | Swagger UI |

## Quick Start (Local)

```bash
cd app
pip install -r requirements.txt
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

## Phase-by-Phase Deployment Guide

### Phase 1 — Local Development
```bash
cd app
pip install -r requirements.txt
pytest tests/ -v
uvicorn main:app --reload
# Visit http://localhost:8000/docs
```

### Phase 2 — Docker Build & ECR Push
```bash
# Create ECR repository
aws ecr create-repository --repository-name fastapi-eks-monitor --region ap-south-1

# Login to ECR
aws ecr get-login-password --region ap-south-1 | docker login --username AWS --password-stdin <ACCOUNT_ID>.dkr.ecr.ap-south-1.amazonaws.com

# Build & push
cd app
docker build -t fastapi-eks-monitor .
docker tag fastapi-eks-monitor:latest <ACCOUNT_ID>.dkr.ecr.ap-south-1.amazonaws.com/fastapi-eks-monitor:latest
docker push <ACCOUNT_ID>.dkr.ecr.ap-south-1.amazonaws.com/fastapi-eks-monitor:latest
```

### Phase 3 — Provision EKS Cluster
```bash
eksctl create cluster \
  --name fastapi-cluster \
  --region ap-south-1 \
  --nodegroup-name standard-workers \
  --node-type t3.medium \
  --nodes 2 \
  --nodes-min 1 \
  --nodes-max 3 \
  --managed
```

### Phase 4 — Deploy to Kubernetes
```bash
# Update deployment.yaml with your ECR image URI first!
kubectl apply -f k8s/
kubectl get pods
kubectl get svc  # Grab the external LoadBalancer URL
```

### Phase 5 — CI/CD Setup
Add these GitHub Secrets:
- `AWS_ACCESS_KEY_ID`
- `AWS_SECRET_ACCESS_KEY`
- `AWS_REGION` (ap-south-1)
- `ECR_REPOSITORY` (fastapi-eks-monitor)
- `EKS_CLUSTER_NAME` (fastapi-cluster)

### Phase 6 — Monitoring Stack
```bash
helm repo add prometheus-community https://prometheus-community.github.io/helm-charts
helm repo update
helm install monitoring prometheus-community/kube-prometheus-stack \
  --namespace monitoring --create-namespace \
  -f helm/values-prometheus.yaml

# Access Grafana
kubectl port-forward svc/monitoring-grafana 3000:80 -n monitoring
# Login: admin / admin123
# Import dashboard ID 11159 for FastAPI metrics
```

## Testing HPA Auto-Scaling
```bash
# Hit the stress endpoint repeatedly
for i in $(seq 1 100); do curl http://<LB_URL>/stress?intensity=5000 & done

# Watch pods scale
kubectl get hpa -w
```

## Cost Warning
- EKS control plane: ~$0.10/hr
- t3.medium nodes: ~$0.042/hr each
- **Delete cluster when not in use!**
```bash
eksctl delete cluster --name fastapi-cluster --region ap-south-1
```
