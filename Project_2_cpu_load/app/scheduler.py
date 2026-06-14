"""
scheduler.py
------------
Thin wrapper that exposes the AMRLB algorithm as a callable service
for the FastAPI application layer.

Inside the Docker container the layout is:
  /app/
    app/main.py          ← this file's parent
    app/scheduler.py
    paper_algorithms/
    project_algorithm.py ← copied here by the Dockerfile (no spaces)

When running locally from the repo root the layout is:
  Project_2_cpu_load/
    app/scheduler.py
    paper_algorithms/
    My Project/project_algorithm.py
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import List

# ── Path setup ────────────────────────────────────────────────────────────
# Works both inside Docker (/app) and locally (repo root).
_HERE = Path(__file__).resolve().parent          # .../app/
_ROOT = _HERE.parent                             # .../Project_2_cpu_load/  OR  /app/

# Make sure the repo root (or /app) is on sys.path so that
# `paper_algorithms` and `project_algorithm` are importable.
for _p in [str(_ROOT), str(_ROOT / "My Project")]:
    if _p not in sys.path:
        sys.path.insert(0, _p)

# ── Imports ───────────────────────────────────────────────────────────────
from paper_algorithms.core import (          # noqa: E402
    Task,
    VM,
    ScheduledTask,
    compute_metrics,
)
from project_algorithm import (              # noqa: E402
    ProjectConfig,
    project_vms,
    shared_workload,
    schedule_project_algorithm,
)


# ── Public API ────────────────────────────────────────────────────────────

def get_default_vms() -> List[VM]:
    """Return the standard VM fleet used by the AMRLB algorithm."""
    return project_vms()


def run_amrlb(tasks: List[Task], vms: List[VM]) -> dict:
    """
    Run the AMRLB scheduler and return metrics + per-task schedule.

    Returns
    -------
    {
        "metrics":  { makespan, avg_response_time, … },
        "schedule": [ { task_id, vm_id, start_time, … }, … ]
    }
    """
    scheduled: List[ScheduledTask] = schedule_project_algorithm(tasks, vms)
    metrics = compute_metrics(scheduled, vms)

    schedule_out = [
        {
            "task_id":        item.task.task_id,
            "vm_id":          item.vm.vm_id,
            "start_time":     round(item.start_time,     4),
            "finish_time":    round(item.finish_time,    4),
            "response_time":  round(item.response_time,  4),
            "waiting_time":   round(item.waiting_time,   4),
            "execution_time": round(item.execution_time, 4),
            "migration_delay":round(item.migration_delay,4),
        }
        for item in sorted(scheduled, key=lambda r: r.task.task_id)
    ]

    return {
        "metrics":  {k: round(v, 4) for k, v in metrics.items()},
        "schedule": schedule_out,
    }


def run_default_workload(num_tasks: int = 60, seed: int = 11) -> dict:
    """Generate a synthetic workload and run AMRLB on it."""
    config = ProjectConfig(num_tasks=num_tasks, seed=seed)
    vms   = project_vms()
    tasks = shared_workload(config)
    return run_amrlb(tasks, vms)
