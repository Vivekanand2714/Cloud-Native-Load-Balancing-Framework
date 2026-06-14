"""
STAMP-VM Storage Load Balancer — FastAPI REST API
Exposes the novel_storage_balancer algorithm as a production-ready HTTP service
with Swagger UI, health checks, and Prometheus metrics.
"""

from __future__ import annotations

import time
from typing import List, Optional

from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse
from prometheus_client import Counter, Histogram, generate_latest, CONTENT_TYPE_LATEST
from pydantic import BaseModel, Field
from starlette.requests import Request
from starlette.responses import Response

# ── import the algorithm ──────────────────────────────────────────────────────
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from my_algorithm.novel_storage_balancer import run_stamp_vm_simulation

# ── Prometheus metrics ────────────────────────────────────────────────────────
REQUEST_COUNT = Counter(
    "stampvm_requests_total",
    "Total number of API requests",
    ["method", "endpoint", "status"],
)
REQUEST_LATENCY = Histogram(
    "stampvm_request_duration_seconds",
    "API request latency in seconds",
    ["endpoint"],
)
ALGORITHM_LATENCY = Histogram(
    "stampvm_algorithm_duration_seconds",
    "STAMP-VM algorithm execution time in seconds",
)
PLACEMENT_COUNTER = Counter(
    "stampvm_placements_total",
    "Total storage objects placed by the algorithm",
)
REJECTION_COUNTER = Counter(
    "stampvm_rejections_total",
    "Total storage requests rejected by the algorithm",
)
MIGRATION_COUNTER = Counter(
    "stampvm_migrations_total",
    "Total migrations performed by the algorithm",
)

# ── FastAPI app ───────────────────────────────────────────────────────────────
app = FastAPI(
    title="STAMP-VM Storage Load Balancer API",
    description=(
        "REST API for the **STAMP-VM** (Spatio-Temporal Adaptive Multi-resource Placement "
        "for VM-backed Storage) algorithm. "
        "This novel heuristic balances storage requests across VM-backed nodes using "
        "temporal, energy, headroom, and stability scores."
    ),
    version="1.0.0",
    contact={"name": "Cloud Computing Project", "email": "project@university.edu"},
    license_info={"name": "MIT"},
)


# ── Middleware: record every request ─────────────────────────────────────────
@app.middleware("http")
async def metrics_middleware(request: Request, call_next):
    start = time.time()
    response = await call_next(request)
    duration = time.time() - start
    REQUEST_COUNT.labels(
        method=request.method,
        endpoint=request.url.path,
        status=response.status_code,
    ).inc()
    REQUEST_LATENCY.labels(endpoint=request.url.path).observe(duration)
    return response


# ── Pydantic schemas ──────────────────────────────────────────────────────────
class NodeSpec(BaseModel):
    node_id: str = Field(..., example="VM-N1", description="Unique node identifier")
    vm_capacity: int = Field(..., ge=1, example=12, description="Maximum VMs the node can host")
    active_vms: int = Field(..., ge=0, example=4, description="Currently active VMs")
    cpu_utilization: float = Field(..., ge=0.0, le=1.0, example=0.42, description="Current CPU utilization [0-1]")
    memory_utilization: float = Field(..., ge=0.0, le=1.0, example=0.38, description="Current memory utilization [0-1]")
    power_utilization: float = Field(..., ge=0.0, le=1.0, example=0.35, description="Current power utilization [0-1]")
    storage_capacity_gb: float = Field(..., gt=0, example=40.0, description="Total storage capacity in GB")
    used_storage_gb: float = Field(..., ge=0, example=15.0, description="Currently used storage in GB")
    base_latency_ms: float = Field(..., gt=0, example=8.0, description="Base network latency in milliseconds")
    bandwidth_gbps: float = Field(..., gt=0, example=4.5, description="Available bandwidth in Gbps")
    idle_power_watts: float = Field(..., gt=0, example=120.0, description="Idle power consumption in watts")
    max_power_watts: float = Field(..., gt=0, example=310.0, description="Maximum power consumption in watts")


class RequestSpec(BaseModel):
    request_id: str = Field(..., example="R1", description="Unique request identifier")
    size_gb: float = Field(..., gt=0, example=2.4, description="Object size in GB")
    cpu_demand: float = Field(..., ge=0.0, le=1.0, example=0.06, description="CPU demand fraction [0-1]")
    memory_demand: float = Field(..., ge=0.0, le=1.0, example=0.05, description="Memory demand fraction [0-1]")
    io_intensity: float = Field(..., ge=0.0, le=1.0, example=0.50, description="I/O intensity [0-1]")
    deadline_ms: float = Field(..., gt=0, example=9000.0, description="Service deadline in milliseconds")
    ttl_hours: float = Field(..., gt=0, example=6.0, description="Time-to-live in hours")


class SimulationRequest(BaseModel):
    nodes: List[NodeSpec] = Field(..., min_length=1, description="List of VM storage nodes")
    requests: List[RequestSpec] = Field(..., min_length=1, description="List of storage requests to place")
    rebalance_rounds: int = Field(default=2, ge=0, le=10, description="Number of post-placement rebalance rounds")

    model_config = {
        "json_schema_extra": {
            "example": {
                "nodes": [
                    {
                        "node_id": "VM-N1", "vm_capacity": 12, "active_vms": 4,
                        "cpu_utilization": 0.42, "memory_utilization": 0.38,
                        "power_utilization": 0.35, "storage_capacity_gb": 40.0,
                        "used_storage_gb": 15.0, "base_latency_ms": 8.0,
                        "bandwidth_gbps": 4.5, "idle_power_watts": 120.0, "max_power_watts": 310.0,
                    },
                    {
                        "node_id": "VM-N2", "vm_capacity": 10, "active_vms": 5,
                        "cpu_utilization": 0.55, "memory_utilization": 0.51,
                        "power_utilization": 0.48, "storage_capacity_gb": 44.0,
                        "used_storage_gb": 19.5, "base_latency_ms": 9.5,
                        "bandwidth_gbps": 4.0, "idle_power_watts": 130.0, "max_power_watts": 330.0,
                    },
                ],
                "requests": [
                    {
                        "request_id": "R1", "size_gb": 2.4, "cpu_demand": 0.06,
                        "memory_demand": 0.05, "io_intensity": 0.50,
                        "deadline_ms": 9000.0, "ttl_hours": 6.0,
                    },
                    {
                        "request_id": "R2", "size_gb": 3.2, "cpu_demand": 0.08,
                        "memory_demand": 0.07, "io_intensity": 0.65,
                        "deadline_ms": 12000.0, "ttl_hours": 10.0,
                    },
                ],
                "rebalance_rounds": 2,
            }
        }
    }


class PlacementRow(BaseModel):
    request_id: str
    selected_node: str
    score: Optional[float]
    projected_time_ms: Optional[float]


class ServerRow(BaseModel):
    node_id: str
    vm_capacity: int
    active_vms: int
    cpu_utilization: float
    memory_utilization: float
    power_utilization: float
    used_storage_gb: float
    free_storage_gb: float
    storage_utilization_pct: float
    pressure_score: float
    placements: int
    migrations_in: int
    migrations_out: int


class SimulationResponse(BaseModel):
    algorithm: str
    domain: str
    description: str
    total_requests: int
    accepted_requests: int
    rejected_requests: int
    migrations: int
    average_storage_utilization_pct: float
    max_storage_utilization_pct: float
    average_pressure_score: float
    server_rows: List[ServerRow]
    placement_rows: List[PlacementRow]
    execution_time_ms: float


# ── Routes ────────────────────────────────────────────────────────────────────
@app.get("/health", tags=["Health"], summary="Health check")
def health_check():
    """Returns service health status. Used by Kubernetes liveness and readiness probes."""
    return {"status": "healthy", "service": "stamp-vm-storage-balancer", "version": "1.0.0"}


@app.get("/", tags=["Info"], summary="API information")
def root():
    """Returns basic API information and links to documentation."""
    return {
        "service": "STAMP-VM Storage Load Balancer",
        "version": "1.0.0",
        "docs": "/docs",
        "redoc": "/redoc",
        "metrics": "/metrics",
        "health": "/health",
    }


@app.post(
    "/api/v1/simulate",
    response_model=SimulationResponse,
    tags=["Algorithm"],
    summary="Run STAMP-VM storage placement simulation",
    response_description="Placement results, per-node utilization, and migration statistics",
)
def run_simulation(body: SimulationRequest):
    """
    Execute the **STAMP-VM** algorithm on the provided nodes and storage requests.

    The algorithm:
    1. Scores each candidate node using temporal, energy, headroom, and stability sub-scores.
    2. Places each request on the highest-scoring valid node.
    3. Runs optional rebalance rounds to migrate objects from overloaded nodes.

    Returns per-request placement decisions and per-node final utilization statistics.
    """
    node_specs = [n.model_dump() for n in body.nodes]
    request_specs = [r.model_dump() for r in body.requests]

    t0 = time.perf_counter()
    try:
        with ALGORITHM_LATENCY.time():
            result = run_stamp_vm_simulation(node_specs, request_specs, body.rebalance_rounds)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Algorithm error: {exc}") from exc
    elapsed_ms = (time.perf_counter() - t0) * 1000

    # Update Prometheus counters
    PLACEMENT_COUNTER.inc(result["accepted_requests"])
    REJECTION_COUNTER.inc(result["rejected_requests"])
    MIGRATION_COUNTER.inc(result["migrations"])

    return {**result, "execution_time_ms": round(elapsed_ms, 3)}


@app.get(
    "/api/v1/demo",
    response_model=SimulationResponse,
    tags=["Algorithm"],
    summary="Run a built-in demo simulation",
    response_description="Demo placement results using 3 nodes and 5 requests",
)
def run_demo():
    """
    Runs the STAMP-VM algorithm with a built-in example dataset.
    Useful for quick verification that the service is working correctly.
    """
    demo_nodes = [
        {"node_id": "VM-N1", "vm_capacity": 12, "active_vms": 4, "cpu_utilization": 0.42,
         "memory_utilization": 0.38, "power_utilization": 0.35, "storage_capacity_gb": 40.0,
         "used_storage_gb": 15.0, "base_latency_ms": 8.0, "bandwidth_gbps": 4.5,
         "idle_power_watts": 120.0, "max_power_watts": 310.0},
        {"node_id": "VM-N2", "vm_capacity": 10, "active_vms": 5, "cpu_utilization": 0.55,
         "memory_utilization": 0.51, "power_utilization": 0.48, "storage_capacity_gb": 44.0,
         "used_storage_gb": 19.5, "base_latency_ms": 9.5, "bandwidth_gbps": 4.0,
         "idle_power_watts": 130.0, "max_power_watts": 330.0},
        {"node_id": "VM-N3", "vm_capacity": 14, "active_vms": 6, "cpu_utilization": 0.47,
         "memory_utilization": 0.44, "power_utilization": 0.40, "storage_capacity_gb": 48.0,
         "used_storage_gb": 16.0, "base_latency_ms": 7.5, "bandwidth_gbps": 5.0,
         "idle_power_watts": 110.0, "max_power_watts": 300.0},
    ]
    demo_requests = [
        {"request_id": "R1", "size_gb": 2.4, "cpu_demand": 0.06, "memory_demand": 0.05,
         "io_intensity": 0.50, "deadline_ms": 9000.0, "ttl_hours": 6.0},
        {"request_id": "R2", "size_gb": 3.2, "cpu_demand": 0.08, "memory_demand": 0.07,
         "io_intensity": 0.65, "deadline_ms": 12000.0, "ttl_hours": 10.0},
        {"request_id": "R3", "size_gb": 1.8, "cpu_demand": 0.05, "memory_demand": 0.04,
         "io_intensity": 0.40, "deadline_ms": 7000.0, "ttl_hours": 4.0},
        {"request_id": "R4", "size_gb": 4.5, "cpu_demand": 0.10, "memory_demand": 0.09,
         "io_intensity": 0.72, "deadline_ms": 15000.0, "ttl_hours": 18.0},
        {"request_id": "R5", "size_gb": 2.1, "cpu_demand": 0.07, "memory_demand": 0.05,
         "io_intensity": 0.55, "deadline_ms": 8500.0, "ttl_hours": 8.0},
    ]
    t0 = time.perf_counter()
    with ALGORITHM_LATENCY.time():
        result = run_stamp_vm_simulation(demo_nodes, demo_requests, rebalance_rounds=2)
    elapsed_ms = (time.perf_counter() - t0) * 1000
    return {**result, "execution_time_ms": round(elapsed_ms, 3)}


@app.get("/metrics", tags=["Monitoring"], summary="Prometheus metrics endpoint")
def metrics():
    """Exposes Prometheus-compatible metrics for scraping by a Prometheus server."""
    return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)
