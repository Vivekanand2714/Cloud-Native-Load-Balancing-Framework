from __future__ import annotations

import math
import random
from dataclasses import dataclass
from typing import Dict, Iterable, List, Sequence


@dataclass(frozen=True)
class Task:
    task_id: int
    length_mi: int
    arrival_time: float
    bandwidth_mb: int
    ram_requirement_mb: int
    cpu_requirement: int


@dataclass(frozen=True)
class VM:
    vm_id: int
    mips: int
    bandwidth_mbps: int
    ram_mb: int
    cpu_cores: int
    node_id: int = 1
    cluster_id: int = 1


@dataclass
class ScheduledTask:
    task: Task
    vm: VM
    start_time: float
    finish_time: float
    migration_delay: float = 0.0

    @property
    def response_time(self) -> float:
        return self.finish_time - self.task.arrival_time

    @property
    def waiting_time(self) -> float:
        return self.start_time - self.task.arrival_time

    @property
    def execution_time(self) -> float:
        return self.finish_time - self.start_time


def generate_workload(
    num_tasks: int,
    seed: int,
    min_length: int = 20_000,
    max_length: int = 400_000,
    arrival_min_gap: float = 0.0,
    arrival_max_gap: float = 6.0,
    min_bandwidth: int = 100,
    max_bandwidth: int = 1000,
    min_ram: int = 128,
    max_ram: int = 1024,
    min_cpu: int = 1,
    max_cpu: int = 2,
) -> List[Task]:
    rng = random.Random(seed)
    current_time = 0.0
    tasks: List[Task] = []
    for task_id in range(1, num_tasks + 1):
        current_time += rng.uniform(arrival_min_gap, arrival_max_gap)
        tasks.append(
            Task(
                task_id=task_id,
                length_mi=rng.randint(min_length, max_length),
                arrival_time=round(current_time, 3),
                bandwidth_mb=rng.randint(min_bandwidth, max_bandwidth),
                ram_requirement_mb=rng.randint(min_ram, max_ram),
                cpu_requirement=rng.randint(min_cpu, max_cpu),
            )
        )
    return tasks


def default_vms() -> List[VM]:
    return [
        VM(vm_id=1, mips=200, bandwidth_mbps=100, ram_mb=512, cpu_cores=1, node_id=1, cluster_id=1),
        VM(vm_id=2, mips=400, bandwidth_mbps=250, ram_mb=1024, cpu_cores=1, node_id=1, cluster_id=2),
        VM(vm_id=3, mips=600, bandwidth_mbps=500, ram_mb=1024, cpu_cores=1, node_id=2, cluster_id=1),
        VM(vm_id=4, mips=800, bandwidth_mbps=750, ram_mb=2048, cpu_cores=1, node_id=2, cluster_id=2),
        VM(vm_id=5, mips=1000, bandwidth_mbps=1000, ram_mb=2048, cpu_cores=1, node_id=3, cluster_id=1),
    ]


def paper4_vms() -> List[VM]:
    return [
        VM(vm_id=1, mips=400, bandwidth_mbps=300, ram_mb=1024, cpu_cores=1, node_id=1, cluster_id=1),
        VM(vm_id=2, mips=450, bandwidth_mbps=350, ram_mb=1024, cpu_cores=1, node_id=1, cluster_id=2),
        VM(vm_id=3, mips=500, bandwidth_mbps=400, ram_mb=1024, cpu_cores=1, node_id=2, cluster_id=1),
        VM(vm_id=4, mips=550, bandwidth_mbps=450, ram_mb=1024, cpu_cores=1, node_id=2, cluster_id=2),
    ]


def task_runtime(task: Task, vm: VM) -> float:
    return task.length_mi / vm.mips


def schedule_on_vm(task: Task, vm: VM, ready_time: float, extra_delay: float = 0.0) -> ScheduledTask:
    start_time = max(task.arrival_time, ready_time) + extra_delay
    finish_time = start_time + task_runtime(task, vm)
    return ScheduledTask(
        task=task,
        vm=vm,
        start_time=start_time,
        finish_time=finish_time,
        migration_delay=extra_delay,
    )


def migration_penalty(task: Task, source: VM, target: VM) -> float:
    rate = max(1, min(source.bandwidth_mbps, target.bandwidth_mbps))
    return task.bandwidth_mb / rate


def summarize_by_vm(schedule: Sequence[ScheduledTask], vms: Sequence[VM]) -> Dict[int, Dict[str, float]]:
    summary: Dict[int, Dict[str, float]] = {
        vm.vm_id: {
            "task_count": 0.0,
            "busy_time": 0.0,
            "finish_time": 0.0,
            "last_start_time": 0.0,
            "queue_depth": 0.0,
        }
        for vm in vms
    }
    for item in schedule:
        info = summary[item.vm.vm_id]
        info["task_count"] += 1
        info["busy_time"] += item.execution_time
        info["finish_time"] = max(info["finish_time"], item.finish_time)
        info["last_start_time"] = max(info["last_start_time"], item.start_time)
    return summary


def compute_metrics(schedule: Sequence[ScheduledTask], vms: Sequence[VM]) -> Dict[str, float]:
    if not schedule:
        return {
            "makespan": 0.0,
            "avg_response_time": 0.0,
            "avg_waiting_time": 0.0,
            "avg_execution_time": 0.0,
            "throughput": 0.0,
            "avg_utilization": 0.0,
            "load_balance_stddev": 0.0,
            "migration_overhead": 0.0,
        }

    makespan = max(item.finish_time for item in schedule)
    avg_response_time = sum(item.response_time for item in schedule) / len(schedule)
    avg_waiting_time = sum(item.waiting_time for item in schedule) / len(schedule)
    avg_execution_time = sum(item.execution_time for item in schedule) / len(schedule)
    throughput = len(schedule) / makespan if makespan else 0.0
    migration_overhead = sum(item.migration_delay for item in schedule)

    per_vm = summarize_by_vm(schedule, vms)
    utilizations = [info["busy_time"] / makespan if makespan else 0.0 for info in per_vm.values()]
    avg_utilization = sum(utilizations) / len(utilizations)
    variance = sum((value - avg_utilization) ** 2 for value in utilizations) / len(utilizations)
    load_balance_stddev = math.sqrt(variance)

    return {
        "makespan": makespan,
        "avg_response_time": avg_response_time,
        "avg_waiting_time": avg_waiting_time,
        "avg_execution_time": avg_execution_time,
        "throughput": throughput,
        "avg_utilization": avg_utilization,
        "load_balance_stddev": load_balance_stddev,
        "migration_overhead": migration_overhead,
    }


def clone_task_map(vm_tasks: Dict[int, List[Task]]) -> Dict[int, List[Task]]:
    return {vm_id: list(tasks) for vm_id, tasks in vm_tasks.items()}


def print_task_preview(tasks: Sequence[Task], limit: int = 6) -> None:
    print("Workload preview")
    for task in tasks[:limit]:
        print(
            f"  T{task.task_id}: length_mi={task.length_mi}, arrival={task.arrival_time:.3f}, "
            f"bandwidth_mb={task.bandwidth_mb}, ram_mb={task.ram_requirement_mb}, cpu={task.cpu_requirement}"
        )
    if len(tasks) > limit:
        print(f"  ... {len(tasks) - limit} more tasks")
    print()


def print_vm_preview(vms: Sequence[VM]) -> None:
    print("VM configuration")
    for vm in vms:
        print(
            f"  VM{vm.vm_id}: node={vm.node_id}, cluster={vm.cluster_id}, mips={vm.mips}, "
            f"ram_mb={vm.ram_mb}, bandwidth_mbps={vm.bandwidth_mbps}, cpu_cores={vm.cpu_cores}"
        )
    print()


def print_metrics(name: str, metrics: Dict[str, float]) -> None:
    print(f"Algorithm: {name}")
    for key, value in metrics.items():
        print(f"  {key}: {value:.4f}")
    print()


def flatten(iterable: Iterable[Sequence[ScheduledTask]]) -> List[ScheduledTask]:
    merged: List[ScheduledTask] = []
    for group in iterable:
        merged.extend(group)
    return merged
