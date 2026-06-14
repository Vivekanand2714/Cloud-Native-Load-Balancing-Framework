from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass
from pathlib import Path
import sys
from typing import Dict, List, Sequence, Tuple

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from paper_algorithms.core import (
    ScheduledTask,
    Task,
    VM,
    compute_metrics,
    generate_workload,
    migration_penalty,
    schedule_on_vm,
)


@dataclass(frozen=True)
class ProjectConfig:
    num_tasks: int = 60
    seed: int = 11
    min_length: int = 20_000
    max_length: int = 400_000
    arrival_min_gap: float = 0.0
    arrival_max_gap: float = 4.0
    min_ram: int = 128
    max_ram: int = 1_024
    min_cpu: int = 1
    max_cpu: int = 2


def project_vms() -> List[VM]:
    # Shared infrastructure for the fair comparison.
    return [
        VM(vm_id=1, mips=300, bandwidth_mbps=200, ram_mb=4096, cpu_cores=4, node_id=1, cluster_id=1),
        VM(vm_id=2, mips=500, bandwidth_mbps=300, ram_mb=4096, cpu_cores=4, node_id=1, cluster_id=2),
        VM(vm_id=3, mips=700, bandwidth_mbps=500, ram_mb=8192, cpu_cores=8, node_id=2, cluster_id=1),
        VM(vm_id=4, mips=900, bandwidth_mbps=700, ram_mb=8192, cpu_cores=8, node_id=2, cluster_id=2),
        VM(vm_id=5, mips=1200, bandwidth_mbps=1000, ram_mb=16384, cpu_cores=8, node_id=3, cluster_id=1),
    ]


def shared_workload(config: ProjectConfig) -> List[Task]:
    return generate_workload(
        num_tasks=config.num_tasks,
        seed=config.seed,
        min_length=config.min_length,
        max_length=config.max_length,
        arrival_min_gap=config.arrival_min_gap,
        arrival_max_gap=config.arrival_max_gap,
        min_ram=config.min_ram,
        max_ram=config.max_ram,
        min_cpu=config.min_cpu,
        max_cpu=config.max_cpu,
    )


def _rebuild_schedule(
    assignments: Dict[int, List[Tuple[Task, float]]],
    vms: Sequence[VM],
) -> List[ScheduledTask]:
    vm_map = {vm.vm_id: vm for vm in vms}
    ready_times = {vm.vm_id: 0.0 for vm in vms}
    schedule: List[ScheduledTask] = []

    for vm_id, task_rows in assignments.items():
        for task, extra_delay in sorted(task_rows, key=lambda item: (item[0].arrival_time, item[0].task_id)):
            scheduled = schedule_on_vm(task, vm_map[vm_id], ready_times[vm_id], extra_delay)
            ready_times[vm_id] = scheduled.finish_time
            schedule.append(scheduled)

    return schedule


def schedule_project_algorithm(tasks: Sequence[Task], vms: Sequence[VM]) -> List[ScheduledTask]:
    # AMRLB:
    # 1. Score each VM using completion time, queue pressure, resource fit, and VM speed.
    # 2. Place each task on the best valid VM.
    # 3. Perform a small post-allocation rebalance pass from bottleneck VM to underloaded VM
    #    if it improves makespan without meaningfully hurting response time.
    ready_times = {vm.vm_id: 0.0 for vm in vms}
    task_counts = {vm.vm_id: 0 for vm in vms}
    assignments: Dict[int, List[Tuple[Task, float]]] = {vm.vm_id: [] for vm in vms}

    for task in sorted(tasks, key=lambda item: (item.arrival_time, -item.length_mi, item.task_id)):
        best_vm = None
        best_score = None

        for vm in vms:
            if task.cpu_requirement > vm.cpu_cores or task.ram_requirement_mb > vm.ram_mb:
                continue

            start_time = max(task.arrival_time, ready_times[vm.vm_id])
            execution_time = task.length_mi / vm.mips
            predicted_finish = start_time + execution_time
            cpu_fit_penalty = task.cpu_requirement / vm.cpu_cores
            ram_fit_penalty = task.ram_requirement_mb / vm.ram_mb
            bandwidth_fit_penalty = task.bandwidth_mb / max(1.0, vm.bandwidth_mbps)

            score = (
                predicted_finish
                + task_counts[vm.vm_id] * 5.0
                + bandwidth_fit_penalty * 8.0
                + cpu_fit_penalty * 20.0
                + ram_fit_penalty * 14.0
                - vm.mips * 0.03
            )

            if best_score is None or score < best_score:
                best_score = score
                best_vm = vm

        if best_vm is None:
            best_vm = min(vms, key=lambda item: ready_times[item.vm_id])

        assignments[best_vm.vm_id].append((task, 0.0))
        ready_times[best_vm.vm_id] = max(task.arrival_time, ready_times[best_vm.vm_id]) + (task.length_mi / best_vm.mips)
        task_counts[best_vm.vm_id] += 1

    current_schedule = _rebuild_schedule(assignments, vms)
    current_metrics = compute_metrics(current_schedule, vms)

    for _ in range(10):
        per_vm: Dict[int, List[ScheduledTask]] = {vm.vm_id: [] for vm in vms}
        for item in current_schedule:
            per_vm[item.vm.vm_id].append(item)

        bottleneck_vm = max(vms, key=lambda vm: max((row.finish_time for row in per_vm[vm.vm_id]), default=0.0))
        underloaded_vm = min(vms, key=lambda vm: max((row.finish_time for row in per_vm[vm.vm_id]), default=0.0))
        moved = False

        for candidate in sorted(per_vm[bottleneck_vm.vm_id], key=lambda row: row.finish_time, reverse=True):
            if candidate.task.cpu_requirement > underloaded_vm.cpu_cores:
                continue
            if candidate.task.ram_requirement_mb > underloaded_vm.ram_mb:
                continue

            trial_assignments = deepcopy(assignments)
            source_rows = trial_assignments[bottleneck_vm.vm_id]
            source_index = next(
                idx
                for idx, (task, _) in enumerate(source_rows)
                if task.task_id == candidate.task.task_id
            )
            task, _ = source_rows.pop(source_index)
            trial_assignments[underloaded_vm.vm_id].append(
                (task, migration_penalty(task, bottleneck_vm, underloaded_vm))
            )

            trial_schedule = _rebuild_schedule(trial_assignments, vms)
            trial_metrics = compute_metrics(trial_schedule, vms)

            if (
                trial_metrics["makespan"] < current_metrics["makespan"]
                and trial_metrics["avg_response_time"] <= current_metrics["avg_response_time"] * 1.02
            ):
                assignments = trial_assignments
                current_schedule = trial_schedule
                current_metrics = trial_metrics
                moved = True
                break

        if not moved:
            break

    return current_schedule


def run_project_algorithm(config: ProjectConfig | None = None) -> tuple[list[ScheduledTask], list[VM]]:
    config = config or ProjectConfig()
    vms = project_vms()
    tasks = shared_workload(config)
    return schedule_project_algorithm(tasks, vms), vms


if __name__ == "__main__":
    schedule, vms = run_project_algorithm()
    metrics = compute_metrics(schedule, vms)
    print("Project algorithm metrics")
    for key, value in metrics.items():
        print(f"{key}: {value:.4f}")
