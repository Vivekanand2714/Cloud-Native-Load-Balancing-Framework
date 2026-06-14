from __future__ import annotations

import argparse
import math
import random
from dataclasses import dataclass
from typing import Callable, Dict, Iterable, List, Sequence, Tuple


@dataclass(frozen=True)
class Task:
    task_id: int
    length_mi: int
    arrival_time: float
    bandwidth_mb: int


@dataclass(frozen=True)
class VM:
    vm_id: int
    mips: int
    bandwidth_mbps: int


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
    min_length: int,
    max_length: int,
    arrival_gap: Tuple[float, float],
    min_bandwidth: int,
    max_bandwidth: int,
) -> List[Task]:
    rng = random.Random(seed)
    current_time = 0.0
    tasks: List[Task] = []
    for task_id in range(1, num_tasks + 1):
        current_time += rng.uniform(*arrival_gap)
        tasks.append(
            Task(
                task_id=task_id,
                length_mi=rng.randint(min_length, max_length),
                arrival_time=round(current_time, 3),
                bandwidth_mb=rng.randint(min_bandwidth, max_bandwidth),
            )
        )
    return tasks


def default_vms() -> List[VM]:
    return [
        VM(vm_id=1, mips=200, bandwidth_mbps=100),
        VM(vm_id=2, mips=400, bandwidth_mbps=250),
        VM(vm_id=3, mips=600, bandwidth_mbps=500),
        VM(vm_id=4, mips=800, bandwidth_mbps=750),
        VM(vm_id=5, mips=1000, bandwidth_mbps=1000),
    ]


def task_runtime(task: Task, vm: VM) -> float:
    return task.length_mi / vm.mips


def migration_penalty(task: Task, source: VM, target: VM) -> float:
    transfer_rate = max(1, min(source.bandwidth_mbps, target.bandwidth_mbps))
    return task.bandwidth_mb / transfer_rate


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


def simulate_greedy(
    tasks: Sequence[Task],
    vms: Sequence[VM],
    choose_vm: Callable[[Task, Sequence[VM], Dict[int, float], Dict[int, List[ScheduledTask]]], VM],
) -> List[ScheduledTask]:
    ready_times = {vm.vm_id: 0.0 for vm in vms}
    vm_histories: Dict[int, List[ScheduledTask]] = {vm.vm_id: [] for vm in vms}
    schedule: List[ScheduledTask] = []

    for task in sorted(tasks, key=lambda item: (item.arrival_time, item.task_id)):
        vm = choose_vm(task, vms, ready_times, vm_histories)
        scheduled = schedule_on_vm(task, vm, ready_times[vm.vm_id])
        ready_times[vm.vm_id] = scheduled.finish_time
        vm_histories[vm.vm_id].append(scheduled)
        schedule.append(scheduled)

    return schedule


def algo_round_robin(tasks: Sequence[Task], vms: Sequence[VM]) -> List[ScheduledTask]:
    index = {"value": 0}

    def choose_vm(task: Task, available_vms: Sequence[VM], ready_times: Dict[int, float], _: Dict[int, List[ScheduledTask]]) -> VM:
        vm = available_vms[index["value"] % len(available_vms)]
        index["value"] += 1
        return vm

    return simulate_greedy(tasks, vms, choose_vm)


def algo_least_loaded(tasks: Sequence[Task], vms: Sequence[VM]) -> List[ScheduledTask]:
    def choose_vm(task: Task, available_vms: Sequence[VM], ready_times: Dict[int, float], _: Dict[int, List[ScheduledTask]]) -> VM:
        return min(
            available_vms,
            key=lambda vm: (
                max(task.arrival_time, ready_times[vm.vm_id]),
                ready_times[vm.vm_id],
                -vm.mips,
                vm.vm_id,
            ),
        )

    return simulate_greedy(tasks, vms, choose_vm)


def algo_score_based(tasks: Sequence[Task], vms: Sequence[VM]) -> List[ScheduledTask]:
    def choose_vm(task: Task, available_vms: Sequence[VM], ready_times: Dict[int, float], histories: Dict[int, List[ScheduledTask]]) -> VM:
        best_vm = available_vms[0]
        best_score = -math.inf
        for vm in available_vms:
            predicted_start = max(task.arrival_time, ready_times[vm.vm_id])
            predicted_finish = predicted_start + task_runtime(task, vm)
            waiting = predicted_start - task.arrival_time
            recent_count = len(histories[vm.vm_id])
            utilization_penalty = ready_times[vm.vm_id] / max(1.0, task.arrival_time + 1.0)
            bandwidth_bonus = vm.bandwidth_mbps / 1000.0
            score = (
                (vm.mips / 1000.0) * 0.45
                + bandwidth_bonus * 0.15
                - predicted_finish * 0.0008
                - waiting * 0.003
                - utilization_penalty * 0.25
                - recent_count * 0.02
            )
            if score > best_score:
                best_score = score
                best_vm = vm
        return best_vm

    return simulate_greedy(tasks, vms, choose_vm)


def algo_demand_responsive(tasks: Sequence[Task], vms: Sequence[VM]) -> List[ScheduledTask]:
    arrival_rate = len(tasks) / max(1.0, tasks[-1].arrival_time if tasks else 1.0)

    def choose_vm(task: Task, available_vms: Sequence[VM], ready_times: Dict[int, float], histories: Dict[int, List[ScheduledTask]]) -> VM:
        best_vm = available_vms[0]
        best_score = -math.inf
        for vm in available_vms:
            queue_delay = max(0.0, ready_times[vm.vm_id] - task.arrival_time)
            service_time = task_runtime(task, vm)
            capacity_factor = vm.mips / max(1.0, task.length_mi / 1000.0)
            queue_factor = 1.0 / (1.0 + queue_delay)
            demand_factor = 1.0 / (1.0 + arrival_rate * service_time / max(1.0, vm.mips / 200.0))
            balance_penalty = len(histories[vm.vm_id]) * 0.03
            score = capacity_factor * 0.40 + queue_factor * 0.35 + demand_factor * 0.25 - balance_penalty
            if score > best_score:
                best_score = score
                best_vm = vm
        return best_vm

    return simulate_greedy(tasks, vms, choose_vm)


def rebuild_schedule(vm_tasks: Dict[int, List[Task]], vm_map: Dict[int, VM], migrated: Iterable[Tuple[int, int, int]]) -> List[ScheduledTask]:
    schedule: List[ScheduledTask] = []
    migration_lookup = {(task_id, source_vm, target_vm): True for task_id, source_vm, target_vm in migrated}

    for vm_id, tasks in vm_tasks.items():
        vm = vm_map[vm_id]
        ready_time = 0.0
        for task in sorted(tasks, key=lambda item: (item.arrival_time, item.task_id)):
            extra_delay = 0.0
            for from_vm_id in vm_map:
                if migration_lookup.get((task.task_id, from_vm_id, vm_id)):
                    extra_delay = migration_penalty(task, vm_map[from_vm_id], vm)
                    break
            scheduled = schedule_on_vm(task, vm, ready_time, extra_delay=extra_delay)
            ready_time = scheduled.finish_time
            schedule.append(scheduled)

    return schedule


def algo_threshold_migration(tasks: Sequence[Task], vms: Sequence[VM]) -> List[ScheduledTask]:
    # Paper 1 inspired:
    # 1. Sort tasks by descending length and VMs by descending capacity.
    # 2. Allocate tasks initially.
    # 3. Rebalance by migrating queued tasks from overloaded VMs to underloaded VMs.
    sorted_tasks = sorted(tasks, key=lambda task: (-task.length_mi, task.arrival_time, task.task_id))
    sorted_vms = sorted(vms, key=lambda vm: (-vm.mips, vm.vm_id))
    vm_tasks: Dict[int, List[Task]] = {vm.vm_id: [] for vm in sorted_vms}

    for index, task in enumerate(sorted_tasks):
        vm = sorted_vms[index % len(sorted_vms)]
        vm_tasks[vm.vm_id].append(task)

    vm_map = {vm.vm_id: vm for vm in sorted_vms}
    migrated: List[Tuple[int, int, int]] = []

    for _ in range(25):
        provisional = rebuild_schedule(vm_tasks, vm_map, migrated)
        per_vm = summarize_by_vm(provisional, sorted_vms)
        finish_times = [item["finish_time"] for item in per_vm.values()]
        avg_finish = sum(finish_times) / len(finish_times)
        makespan = max(finish_times)
        overloaded = [
            vm_id for vm_id, info in per_vm.items()
            if info["finish_time"] > avg_finish * 1.20 and len(vm_tasks[vm_id]) > 1
        ]
        underloaded = [
            vm_id for vm_id, info in per_vm.items()
            if info["finish_time"] < avg_finish * 0.70
        ]

        if not overloaded or not underloaded:
            break

        source_vm_id = max(overloaded, key=lambda vm_id: per_vm[vm_id]["finish_time"])
        target_vm_id = min(underloaded, key=lambda vm_id: per_vm[vm_id]["finish_time"])
        movable_tasks = sorted(
            vm_tasks[source_vm_id],
            key=lambda item: (item.arrival_time, item.length_mi, item.task_id),
            reverse=True,
        )
        moved = False
        for task in movable_tasks:
            candidate_source = list(vm_tasks[source_vm_id])
            candidate_target = list(vm_tasks[target_vm_id])
            candidate_source.remove(task)
            candidate_target.append(task)

            test_layout = dict(vm_tasks)
            test_layout[source_vm_id] = candidate_source
            test_layout[target_vm_id] = candidate_target
            candidate_schedule = rebuild_schedule(test_layout, vm_map, [*migrated, (task.task_id, source_vm_id, target_vm_id)])
            candidate_metrics = compute_metrics(candidate_schedule, sorted_vms)
            current_metrics = compute_metrics(provisional, sorted_vms)

            if candidate_metrics["makespan"] <= current_metrics["makespan"] * 1.02:
                vm_tasks[source_vm_id] = candidate_source
                vm_tasks[target_vm_id] = candidate_target
                migrated.append((task.task_id, source_vm_id, target_vm_id))
                moved = True
                break
        if not moved:
            break

    return rebuild_schedule(vm_tasks, vm_map, migrated)


def summarize_by_vm(schedule: Sequence[ScheduledTask], vms: Sequence[VM]) -> Dict[int, Dict[str, float]]:
    summary: Dict[int, Dict[str, float]] = {
        vm.vm_id: {
            "task_count": 0.0,
            "busy_time": 0.0,
            "finish_time": 0.0,
            "last_start_time": 0.0,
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
    avg_util = avg_utilization
    variance = sum((value - avg_util) ** 2 for value in utilizations) / len(utilizations)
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


ALGORITHMS: Dict[str, Callable[[Sequence[Task], Sequence[VM]], List[ScheduledTask]]] = {
    "round_robin": algo_round_robin,
    "least_loaded": algo_least_loaded,
    "threshold_migration": algo_threshold_migration,
    "score_based": algo_score_based,
    "demand_responsive": algo_demand_responsive,
}


def print_vm_config(vms: Sequence[VM]) -> None:
    print("VM configuration")
    for vm in vms:
        print(f"  VM{vm.vm_id}: mips={vm.mips}, bandwidth_mbps={vm.bandwidth_mbps}")
    print()


def print_workload_preview(tasks: Sequence[Task], limit: int = 8) -> None:
    print("Workload preview")
    for task in tasks[:limit]:
        print(
            f"  T{task.task_id}: length_mi={task.length_mi}, arrival={task.arrival_time:.3f}, bandwidth_mb={task.bandwidth_mb}"
        )
    if len(tasks) > limit:
        print(f"  ... {len(tasks) - limit} more tasks")
    print()


def print_results(results: Dict[str, Dict[str, float]]) -> None:
    columns = [
        ("algorithm", 22),
        ("makespan", 12),
        ("avg_response", 14),
        ("avg_wait", 12),
        ("throughput", 12),
        ("avg_util", 12),
        ("balance_sd", 12),
        ("migration", 12),
    ]
    header = " ".join(name.ljust(width) for name, width in columns)
    print(header)
    print("-" * len(header))
    for name, metrics in results.items():
        row = [
            name.ljust(22),
            f"{metrics['makespan']:.2f}".ljust(12),
            f"{metrics['avg_response_time']:.2f}".ljust(14),
            f"{metrics['avg_waiting_time']:.2f}".ljust(12),
            f"{metrics['throughput']:.4f}".ljust(12),
            f"{metrics['avg_utilization']:.4f}".ljust(12),
            f"{metrics['load_balance_stddev']:.4f}".ljust(12),
            f"{metrics['migration_overhead']:.2f}".ljust(12),
        ]
        print(" ".join(row))


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Paper-inspired cloud load balancing simulator")
    parser.add_argument("--tasks", type=int, default=40, help="Number of tasks to generate")
    parser.add_argument("--seed", type=int, default=7, help="Random seed for workload generation")
    parser.add_argument(
        "--algorithms",
        nargs="+",
        default=list(ALGORITHMS.keys()),
        choices=list(ALGORITHMS.keys()),
        help="Algorithms to compare",
    )
    parser.add_argument("--min-length", type=int, default=20_000, help="Minimum task length in MI")
    parser.add_argument("--max-length", type=int, default=400_000, help="Maximum task length in MI")
    parser.add_argument("--arrival-min", type=float, default=0.0, help="Minimum arrival gap")
    parser.add_argument("--arrival-max", type=float, default=6.0, help="Maximum arrival gap")
    parser.add_argument("--min-bandwidth", type=int, default=100, help="Minimum task bandwidth demand in MB")
    parser.add_argument("--max-bandwidth", type=int, default=1000, help="Maximum task bandwidth demand in MB")
    parser.add_argument("--preview", action="store_true", help="Print a preview of generated VMs and tasks")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    tasks = generate_workload(
        num_tasks=args.tasks,
        seed=args.seed,
        min_length=args.min_length,
        max_length=args.max_length,
        arrival_gap=(args.arrival_min, args.arrival_max),
        min_bandwidth=args.min_bandwidth,
        max_bandwidth=args.max_bandwidth,
    )
    vms = default_vms()

    if args.preview:
        print_vm_config(vms)
        print_workload_preview(tasks)

    results: Dict[str, Dict[str, float]] = {}
    for algorithm_name in args.algorithms:
        schedule = ALGORITHMS[algorithm_name](tasks, vms)
        results[algorithm_name] = compute_metrics(schedule, vms)

    print_results(results)


if __name__ == "__main__":
    main()
