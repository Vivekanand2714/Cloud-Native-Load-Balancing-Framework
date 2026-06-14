"""
AMRLB CPU Load Balancer — FastAPI REST API
Exposes the project_algorithm (Adaptive Multi-Resource Load Balancer) as a
production-ready HTTP service with Swagger UI, health checks, and Prometheus metrics.
"""

from __future__ import annotations

import time
from typing import Dict, List, Optional

from fastapi import FastAPI, HTTPException
from prometheus_client import Counter, Histogram, generate_latest, CONTENT_TYPE_LATEST
from pydantic import BaseModel, Field
from starlette.requests import Request
from starlette.responses import Response

# ── import the algorithm and its dependencies ─────────────────────────────────
import sys
import os

APP_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, APP_ROOT)

from paper_algorithms.core import (
    Task,
    VM,
    compute_metrics,
    generate_workload,
)

# The algorithm lives in "My Project" (renamed to My_Project in Docker).
# Try both names so local dev (with the space) and Docker (without) both work.
try:
    from My_Project.project_algorithm import schedule_project_algorithm, ProjectConfig
except ModuleNotFoundError:
    import importlib
    _mod = importlib.import_module("My Project.project_algorithm".replace(" ", "_"))
    schedule_project_algorithm = _mod.schedule_project_algorithm  # type: ignore
    ProjectConfig = _mod.ProjectConfig  # type: ignore

# ── Prometheus metrics ────────────────────────────────────────────────────────
REQUEST_COUNT = Counter(
    "amrlb_requests_total",
    "Total number of API requests",
    ["method", "endpoint", "status"],
)
REQUEST_LATENCY = Histogram(
    "amrlb_request_duration_seconds",
    "API request latency in seconds",
    ["endpoint"],
)
ALGORITHM_LATENCY = Histogram(
    "amrlb_algorithm_duration_seconds",
    "AMRLB algorithm execution time in seconds",
)
TASKS_SCHEDULED = Counter(
    "amrlb_tasks_scheduled_total",
    "Total tasks scheduled by the algorithm",
)
MIGRATIONS_PERFORMED = Counter(
    "amrlb_migrations_total",
    "Total migration operations performed during rebalancing",
)

# ── FastAPI app ───────────────────────────────────────────────────────────────
app = FastAPI(
    title="AMRLB CPU Load Balancer API",
    description=(
        "REST API for the **AMRLB** (Adaptive Multi-Resource Load Balancer) algorithm. "
        "This novel heuristic schedules tasks across heterogeneous VMs using a composite "
        "score based on predicted finish time, queue pressure, CPU fit, RAM fit, and "
        "bandwidth fit, followed by a post-allocation rebalance pass."
    ),
    version="1.0.0",
    contact={"name": "Cloud Computing Project", "email": "project@university.edu"},
    license_info={"name": "MIT"},
)


# ── Middleware ────────────────────────────────────────────────────────────────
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
class TaskSpec(BaseModel):
    task_id: int = Field(..., ge=1, example=1, description="Unique task identifier")
    length_mi: int = Field(..., ge=1, example=150000, description="Task length in million instructions")
    arrival_time: float = Field(..., ge=0.0, example=0.0, description="Task arrival time in seconds")
    bandwidth_mb: int = Field(..., ge=1, example=500, description="Required bandwidth in MB")
    ram_requirement_mb: int = Field(..., ge=1, example=512, description="Required RAM in MB")
    cpu_requirement: int = Field(..., ge=1, example=1, description="Required CPU cores")


class VMSpec(BaseModel):
    vm_id: int = Field(..., ge=1, example=1, description="Unique VM identifier")
    mips: int = Field(..., ge=1, example=500, description="VM processing speed in MIPS")
    bandwidth_mbps: int = Field(..., ge=1, example=300, description="VM bandwidth in Mbps")
    ram_mb: int = Field(..., ge=1, example=4096, description="VM RAM in MB")
    cpu_cores: int = Field(..., ge=1, example=4, description="Number of CPU cores")
    node_id: int = Field(default=1, ge=1, description="Physical node ID")
    cluster_id: int = Field(default=1, ge=1, description="Cluster ID")


class ScheduleRequest(BaseModel):
    tasks: List[TaskSpec] = Field(..., min_length=1, description="List of tasks to schedule")
    vms: List[VMSpec] = Field(..., min_length=1, description="List of available VMs")

    model_config = {
        "json_schema_extra": {
            "example": {
                "tasks": [
                    {"task_id": 1, "length_mi": 200000, "arrival_time": 0.0,
                     "bandwidth_mb": 400, "ram_requirement_mb": 512, "cpu_requirement": 1},
                    {"task_id": 2, "length_mi": 150000, "arrival_time": 1.5,
                     "bandwidth_mb": 300, "ram_requirement_mb": 256, "cpu_requirement": 1},
                    {"task_id": 3, "length_mi": 350000, "arrival_time": 2.0,
                     "bandwidth_mb": 600, "ram_requirement_mb": 1024, "cpu_requirement": 2},
                ],
                "vms": [
                    {"vm_id": 1, "mips": 300, "bandwidth_mbps": 200, "ram_mb": 4096,
                     "cpu_cores": 4, "node_id": 1, "cluster_id": 1},
                    {"vm_id": 2, "mips": 700, "bandwidth_mbps": 500, "ram_mb": 8192,
                     "cpu_cores": 8, "node_id": 2, "cluster_id": 1},
                    {"vm_id": 3, "mips": 1200, "bandwidth_mbps": 1000, "ram_mb": 16384,
                     "cpu_cores": 8, "node_id": 3, "cluster_id": 1},
                ],
            }
        }
    }


class GenerateRequest(BaseModel):
    num_tasks: int = Field(default=60, ge=1, le=500, description="Number of tasks to generate")
    seed: int = Field(default=11, description="Random seed for reproducibility")
    min_length: int = Field(default=20000, ge=1, description="Minimum task length in MI")
    max_length: int = Field(default=400000, ge=1, description="Maximum task length in MI")
    arrival_min_gap: float = Field(default=0.0, ge=0.0, description="Minimum inter-arrival gap (seconds)")
    arrival_max_gap: float = Field(default=4.0, ge=0.0, description="Maximum inter-arrival gap (seconds)")
    min_ram: int = Field(default=128, ge=1, description="Minimum RAM requirement (MB)")
    max_ram: int = Field(default=1024, ge=1, description="Maximum RAM requirement (MB)")
    min_cpu: int = Field(default=1, ge=1, description="Minimum CPU cores required")
    max_cpu: int = Field(default=2, ge=1, description="Maximum CPU cores required")

    model_config = {
        "json_schema_extra": {
            "example": {
                "num_tasks": 60, "seed": 11, "min_length": 20000, "max_length": 400000,
                "arrival_min_gap": 0.0, "arrival_max_gap": 4.0,
                "min_ram": 128, "max_ram": 1024, "min_cpu": 1, "max_cpu": 2,
            }
        }
    }


class ScheduledTaskResult(BaseModel):
    task_id: int
    vm_id: int
    start_time: float
    finish_time: float
    response_time: float
    waiting_time: float
    execution_time: float
    migration_delay: float


class MetricsResult(BaseModel):
    makespan: float
    avg_response_time: float
    avg_waiting_time: float
    avg_execution_time: float
    throughput: float
    avg_utilization: float
    load_balance_stddev: float
    migration_overhead: float


class ScheduleResponse(BaseModel):
    algorithm: str
    description: str
    total_tasks: int
    total_vms: int
    schedule: List[ScheduledTaskResult]
    metrics: MetricsResult
    execution_time_ms: float


# ── Routes ────────────────────────────────────────────────────────────────────
@app.get("/health", tags=["Health"], summary="Health check")
def health_check():
    """Returns service health status. Used by Kubernetes liveness and readiness probes."""
    return {"status": "healthy", "service": "amrlb-cpu-load-balancer", "version": "1.0.0"}


@app.get("/", tags=["Info"], summary="API information")
def root():
    """Returns basic API information and links to documentation."""
    return {
        "service": "AMRLB CPU Load Balancer",
        "version": "1.0.0",
        "docs": "/docs",
        "redoc": "/redoc",
        "metrics": "/metrics",
        "health": "/health",
    }


@app.post(
    "/api/v1/schedule",
    response_model=ScheduleResponse,
    tags=["Algorithm"],
    summary="Schedule tasks using the AMRLB algorithm",
    response_description="Task schedule with per-task timing and aggregate performance metrics",
)
def schedule_tasks(body: ScheduleRequest):
    """
    Execute the **AMRLB** algorithm on the provided tasks and VMs.

    The algorithm:
    1. Sorts tasks by arrival time (longest first for ties).
    2. Scores each VM using predicted finish time, queue depth, CPU/RAM/bandwidth fit.
    3. Assigns each task to the lowest-scoring (best) VM.
    4. Runs up to 10 rebalance iterations: moves tasks from the bottleneck VM to the
       most underloaded VM if makespan improves without degrading response time by >2%.

    Returns the full schedule and aggregate performance metrics.
    """
    tasks = [
        Task(
            task_id=t.task_id,
            length_mi=t.length_mi,
            arrival_time=t.arrival_time,
            bandwidth_mb=t.bandwidth_mb,
            ram_requirement_mb=t.ram_requirement_mb,
            cpu_requirement=t.cpu_requirement,
        )
        for t in body.tasks
    ]
    vms = [
        VM(
            vm_id=v.vm_id,
            mips=v.mips,
            bandwidth_mbps=v.bandwidth_mbps,
            ram_mb=v.ram_mb,
            cpu_cores=v.cpu_cores,
            node_id=v.node_id,
            cluster_id=v.cluster_id,
        )
        for v in body.vms
    ]

    t0 = time.perf_counter()
    try:
        with ALGORITHM_LATENCY.time():
            scheduled = schedule_project_algorithm(tasks, vms)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Algorithm error: {exc}") from exc
    elapsed_ms = (time.perf_counter() - t0) * 1000

    metrics = compute_metrics(scheduled, vms)
    TASKS_SCHEDULED.inc(len(scheduled))
    MIGRATIONS_PERFORMED.inc(metrics["migration_overhead"])

    schedule_out = [
        ScheduledTaskResult(
            task_id=s.task.task_id,
            vm_id=s.vm.vm_id,
            start_time=round(s.start_time, 4),
            finish_time=round(s.finish_time, 4),
            response_time=round(s.response_time, 4),
            waiting_time=round(s.waiting_time, 4),
            execution_time=round(s.execution_time, 4),
            migration_delay=round(s.migration_delay, 4),
        )
        for s in scheduled
    ]

    return ScheduleResponse(
        algorithm="AMRLB",
        description="Adaptive Multi-Resource Load Balancer with post-allocation rebalancing",
        total_tasks=len(tasks),
        total_vms=len(vms),
        schedule=schedule_out,
        metrics=MetricsResult(**{k: round(v, 6) for k, v in metrics.items()}),
        execution_time_ms=round(elapsed_ms, 3),
    )


@app.post(
    "/api/v1/generate-and-schedule",
    response_model=ScheduleResponse,
    tags=["Algorithm"],
    summary="Generate a synthetic workload and schedule it",
    response_description="Schedule and metrics for a randomly generated workload",
)
def generate_and_schedule(body: GenerateRequest):
    """
    Generate a synthetic task workload using the provided parameters, then run
    the AMRLB algorithm on the default 5-VM configuration.

    Useful for benchmarking and performance testing without manually specifying tasks.
    """
    config = ProjectConfig(
        num_tasks=body.num_tasks,
        seed=body.seed,
        min_length=body.min_length,
        max_length=body.max_length,
        arrival_min_gap=body.arrival_min_gap,
        arrival_max_gap=body.arrival_max_gap,
        min_ram=body.min_ram,
        max_ram=body.max_ram,
        min_cpu=body.min_cpu,
        max_cpu=body.max_cpu,
    )
    try:
        from My_Project.project_algorithm import project_vms, shared_workload
    except ModuleNotFoundError:
        import importlib as _il
        _m = _il.import_module("My_Project.project_algorithm")
        project_vms = _m.project_vms  # type: ignore
        shared_workload = _m.shared_workload  # type: ignore

    vms = project_vms()
    tasks = shared_workload(config)

    t0 = time.perf_counter()
    with ALGORITHM_LATENCY.time():
        scheduled = schedule_project_algorithm(tasks, vms)
    elapsed_ms = (time.perf_counter() - t0) * 1000

    metrics = compute_metrics(scheduled, vms)
    TASKS_SCHEDULED.inc(len(scheduled))

    schedule_out = [
        ScheduledTaskResult(
            task_id=s.task.task_id,
            vm_id=s.vm.vm_id,
            start_time=round(s.start_time, 4),
            finish_time=round(s.finish_time, 4),
            response_time=round(s.response_time, 4),
            waiting_time=round(s.waiting_time, 4),
            execution_time=round(s.execution_time, 4),
            migration_delay=round(s.migration_delay, 4),
        )
        for s in scheduled
    ]

    return ScheduleResponse(
        algorithm="AMRLB",
        description="Adaptive Multi-Resource Load Balancer with post-allocation rebalancing",
        total_tasks=len(tasks),
        total_vms=len(vms),
        schedule=schedule_out,
        metrics=MetricsResult(**{k: round(v, 6) for k, v in metrics.items()}),
        execution_time_ms=round(elapsed_ms, 3),
    )


@app.get(
    "/api/v1/demo",
    response_model=ScheduleResponse,
    tags=["Algorithm"],
    summary="Run a built-in demo with default workload",
    response_description="Demo schedule using 60 tasks on 5 VMs",
)
def run_demo():
    """
    Runs the AMRLB algorithm with the default 60-task workload and 5-VM configuration.
    Useful for quick verification that the service is working correctly.
    """
    try:
        from My_Project.project_algorithm import run_project_algorithm
    except ModuleNotFoundError:
        import importlib as _il
        _m = _il.import_module("My_Project.project_algorithm")
        run_project_algorithm = _m.run_project_algorithm  # type: ignore

    t0 = time.perf_counter()
    with ALGORITHM_LATENCY.time():
        scheduled, vms = run_project_algorithm()
    elapsed_ms = (time.perf_counter() - t0) * 1000

    metrics = compute_metrics(scheduled, vms)
    TASKS_SCHEDULED.inc(len(scheduled))

    schedule_out = [
        ScheduledTaskResult(
            task_id=s.task.task_id,
            vm_id=s.vm.vm_id,
            start_time=round(s.start_time, 4),
            finish_time=round(s.finish_time, 4),
            response_time=round(s.response_time, 4),
            waiting_time=round(s.waiting_time, 4),
            execution_time=round(s.execution_time, 4),
            migration_delay=round(s.migration_delay, 4),
        )
        for s in scheduled
    ]

    return ScheduleResponse(
        algorithm="AMRLB",
        description="Adaptive Multi-Resource Load Balancer with post-allocation rebalancing",
        total_tasks=len(scheduled),
        total_vms=len(vms),
        schedule=schedule_out,
        metrics=MetricsResult(**{k: round(v, 6) for k, v in metrics.items()}),
        execution_time_ms=round(elapsed_ms, 3),
    )


@app.get("/metrics", tags=["Monitoring"], summary="Prometheus metrics endpoint")
def metrics():
    """Exposes Prometheus-compatible metrics for scraping by a Prometheus server."""
    return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)
