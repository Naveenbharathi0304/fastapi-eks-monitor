"""
FastAPI EKS Monitor - Main Application
A FastAPI app with health checks, mock data, and Prometheus metrics.
"""

import os
import time
import random
from typing import Optional

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from prometheus_fastapi_instrumentator import Instrumentator

# Optional DynamoDB support
try:
    import boto3
    from botocore.exceptions import ClientError
    DYNAMODB_AVAILABLE = True
except ImportError:
    DYNAMODB_AVAILABLE = False

# ──────────────────────────────────────────────
# App Configuration
# ──────────────────────────────────────────────

app = FastAPI(
    title="FastAPI EKS Monitor",
    description="A cloud-native FastAPI application deployed on AWS EKS with Prometheus monitoring",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ──────────────────────────────────────────────
# Prometheus Metrics Instrumentation
# ──────────────────────────────────────────────

instrumentator = Instrumentator(
    should_group_status_codes=False,
    should_ignore_untemplated=True,
    should_respect_env_var=False,
    excluded_handlers=["/metrics"],
    env_var_name="ENABLE_METRICS",
    inprogress_name="fastapi_inprogress",
    inprogress_labels=True,
)
instrumentator.instrument(app).expose(app, endpoint="/metrics", include_in_schema=True)

# ──────────────────────────────────────────────
# Mock Data (used when DynamoDB is not configured)
# ──────────────────────────────────────────────

MOCK_ITEMS = [
    {"id": "1", "name": "Kubernetes Cluster", "category": "Infrastructure", "status": "running", "region": "ap-south-1"},
    {"id": "2", "name": "FastAPI Service", "category": "Application", "status": "healthy", "region": "ap-south-1"},
    {"id": "3", "name": "Prometheus Monitor", "category": "Observability", "status": "scraping", "region": "ap-south-1"},
    {"id": "4", "name": "Grafana Dashboard", "category": "Observability", "status": "active", "region": "ap-south-1"},
    {"id": "5", "name": "ALB Ingress", "category": "Networking", "status": "listening", "region": "ap-south-1"},
    {"id": "6", "name": "ECR Repository", "category": "Container", "status": "available", "region": "ap-south-1"},
    {"id": "7", "name": "GitHub Actions", "category": "CI/CD", "status": "passing", "region": "global"},
    {"id": "8", "name": "HPA Autoscaler", "category": "Infrastructure", "status": "monitoring", "region": "ap-south-1"},
]

# ──────────────────────────────────────────────
# Optional DynamoDB Client
# ──────────────────────────────────────────────

USE_DYNAMODB = os.getenv("USE_DYNAMODB", "false").lower() == "true"
DYNAMODB_TABLE = os.getenv("DYNAMODB_TABLE", "fastapi-items")
AWS_REGION = os.getenv("AWS_REGION", "us-east-1")


def get_dynamodb_table():
    """Get DynamoDB table resource."""
    if not DYNAMODB_AVAILABLE:
        return None
    try:
        dynamodb = boto3.resource("dynamodb", region_name=AWS_REGION)
        return dynamodb.Table(DYNAMODB_TABLE)
    except Exception:
        return None


# ──────────────────────────────────────────────
# API Endpoints
# ──────────────────────────────────────────────

@app.get("/", tags=["Health"])
async def health_check():
    """
    Health check endpoint.
    Returns the current status of the application.
    """
    return {
        "status": "super-healthy",
        "service": "fastapi-eks-monitor",
        "version": "1.0.0",
        "timestamp": time.time(),
        "environment": os.getenv("ENVIRONMENT", "development"),
        "dynamodb_enabled": USE_DYNAMODB,
    }


@app.get("/health", tags=["Health"])
async def detailed_health():
    """
    Detailed health check for Kubernetes liveness/readiness probes.
    """
    health = {
        "status": "super-healthy",
        "checks": {
            "api": "ok",
            "metrics": "ok",
        }
    }

    if USE_DYNAMODB and DYNAMODB_AVAILABLE:
        try:
            table = get_dynamodb_table()
            if table:
                table.table_status  # This triggers a describe call
                health["checks"]["dynamodb"] = "ok"
            else:
                health["checks"]["dynamodb"] = "unavailable"
        except Exception as e:
            health["checks"]["dynamodb"] = f"error: {str(e)}"
            health["status"] = "degraded"

    return health


@app.get("/items", tags=["Items"])
async def get_items(category: Optional[str] = None):
    """
    Returns a list of items.
    Uses DynamoDB if configured, otherwise returns mock data.
    """
    if USE_DYNAMODB and DYNAMODB_AVAILABLE:
        try:
            table = get_dynamodb_table()
            if table:
                if category:
                    response = table.scan(
                        FilterExpression="category = :cat",
                        ExpressionAttributeValues={":cat": category}
                    )
                else:
                    response = table.scan()
                return {
                    "source": "dynamodb",
                    "count": len(response.get("Items", [])),
                    "items": response.get("Items", []),
                }
        except ClientError as e:
            raise HTTPException(
                status_code=500,
                detail=f"DynamoDB error: {e.response['Error']['Message']}"
            )

    # Use mock data
    items = MOCK_ITEMS
    if category:
        items = [item for item in items if item["category"].lower() == category.lower()]

    return {
        "source": "mock",
        "count": len(items),
        "items": items,
    }


@app.get("/items/{item_id}", tags=["Items"])
async def get_item(item_id: str):
    """
    Returns a single item by ID.
    """
    if USE_DYNAMODB and DYNAMODB_AVAILABLE:
        try:
            table = get_dynamodb_table()
            if table:
                response = table.get_item(Key={"id": item_id})
                if "Item" in response:
                    return {"source": "dynamodb", "item": response["Item"]}
                raise HTTPException(status_code=404, detail="Item not found")
        except ClientError as e:
            raise HTTPException(
                status_code=500,
                detail=f"DynamoDB error: {e.response['Error']['Message']}"
            )

    # Use mock data
    item = next((item for item in MOCK_ITEMS if item["id"] == item_id), None)
    if not item:
        raise HTTPException(status_code=404, detail="Item not found")
    return {"source": "mock", "item": item}


@app.get("/stress", tags=["Testing"])
async def stress_test(intensity: int = 1000):
    """
    CPU stress endpoint for testing HPA autoscaling.
    Performs a CPU-intensive calculation to trigger pod scaling.
    Use with caution in production!
    """
    intensity = min(intensity, 10000)  # Cap at 10000
    start = time.time()
    result = sum(random.random() ** 2 for _ in range(intensity * 1000))
    elapsed = time.time() - start

    return {
        "message": "Stress test completed",
        "intensity": intensity,
        "elapsed_seconds": round(elapsed, 3),
        "result_sample": round(result, 2),
    }


# ──────────────────────────────────────────────
# Startup / Shutdown Events
# ──────────────────────────────────────────────

@app.on_event("startup")
async def startup_event():
    print("[START] FastAPI EKS Monitor is starting up...")
    print(f"   Environment: {os.getenv('ENVIRONMENT', 'development')}")
    print(f"   DynamoDB: {'enabled' if USE_DYNAMODB else 'disabled'}")
    print(f"   Metrics: /metrics")
    print(f"   Docs: /docs")


@app.on_event("shutdown")
async def shutdown_event():
    print("[STOP] FastAPI EKS Monitor is shutting down...")
