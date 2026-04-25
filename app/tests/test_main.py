"""
Tests for FastAPI EKS Monitor application.
"""
import pytest
from fastapi.testclient import TestClient
from main import app


client = TestClient(app)


class TestHealthCheck:
    def test_root_health_check(self):
        response = client.get("/")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "healthy"
        assert data["service"] == "fastapi-eks-monitor"
        assert "version" in data
        assert "timestamp" in data

    def test_detailed_health(self):
        response = client.get("/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "healthy"
        assert "checks" in data
        assert data["checks"]["api"] == "ok"


class TestItems:
    def test_get_all_items(self):
        response = client.get("/items")
        assert response.status_code == 200
        data = response.json()
        assert data["source"] == "mock"
        assert data["count"] > 0
        assert len(data["items"]) > 0

    def test_get_items_by_category(self):
        response = client.get("/items?category=Infrastructure")
        assert response.status_code == 200
        data = response.json()
        for item in data["items"]:
            assert item["category"] == "Infrastructure"

    def test_get_single_item(self):
        response = client.get("/items/1")
        assert response.status_code == 200
        data = response.json()
        assert data["item"]["id"] == "1"

    def test_get_item_not_found(self):
        response = client.get("/items/999")
        assert response.status_code == 404


class TestStress:
    def test_stress_endpoint(self):
        response = client.get("/stress?intensity=10")
        assert response.status_code == 200
        data = response.json()
        assert "elapsed_seconds" in data
        assert data["intensity"] == 10


class TestMetrics:
    def test_metrics_endpoint(self):
        response = client.get("/metrics")
        assert response.status_code == 200
        assert "http_request" in response.text


class TestDocs:
    def test_docs_available(self):
        response = client.get("/docs")
        assert response.status_code == 200

    def test_redoc_available(self):
        response = client.get("/redoc")
        assert response.status_code == 200
