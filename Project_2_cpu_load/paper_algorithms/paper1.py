from __future__ import annotations

from typing import Dict, List, Sequence, Tuple

from .core import (
    ScheduledTask,
    Task,
    VM,
    clone_task_map,
    compute_metrics,
    default_vms,
    generate_workload,
    migration_penalty,
    schedule_on_vm,
    summarize_by_vm,
)


def _rebuild_schedule(vm_tasks: Dict[int, List[Task]], vm_map: Dict[int, VM], migrations: List[Tuple[int, int, int]]) -> List[ScheduledTask]:
    migration_lookup = {(task_id, source_vm, target_vm): True for task_id, source_vm, target_vm in migrations}
    schedule: List[ScheduledTask] = []
    for vm_id, tasks in vm_tasks.items():
        vm = vm_map[vm_id]
        ready_time = 0.0
        for task in sorted(tasks, key=lambda item: (item.arrival_time, item.task_id)):
            extra_delay = 0.0
            for candidate_source in vm_map:
                if migration_lookup.get((task.task_id, candidate_source, vm_id)):
                    extra_delay = migration_penalty(task, vm_map[candidate_source], vm)
                    break
            scheduled = schedule_on_vm(task, vm, ready_time, extra_delay)
            ready_time = scheduled.finish_time
            schedule.append(scheduled)
    return schedule


def schedule_paper1(tasks: Sequence[Task], vms: Sequence[VM]) -> List[ScheduledTask]:
    # Based on paper1:
    # - sort tasks by descending length
    # - sort VMs by descending processing speed
    # - initial allocation in FCFS order over the sorted VM list
    # - classify VMs as overloaded (>80%) / underloaded (<25%)
    # - migrate tasks from overloaded to underloaded VMs and add migration time
    sorted_tasks = sorted(tasks, key=lambda item: (-item.length_mi, item.task_id))
    sorted_vms = sorted(vms, key=lambda item: (-item.mips, item.vm_id))
    vm_tasks: Dict[int, List[Task]] = {vm.vm_id: [] for vm in sorted_vms}

    for index, task in enumerate(sorted_tasks):
        vm = sorted_vms[index % len(sorted_vms)]
        vm_tasks[vm.vm_id].append(task)

    vm_map = {vm.vm_id: vm for vm in sorted_vms}
    migrations: List[Tuple[int, int, int]] = []

    for _ in range(50):
        current_schedule = _rebuild_schedule(vm_tasks, vm_map, migrations)
        per_vm = summarize_by_vm(current_schedule, sorted_vms)
        makespan = max(item["finish_time"] for item in per_vm.values()) if per_vm else 0.0
        if makespan == 0.0:
            break

        overloaded = [
            vm_id for vm_id, info in per_vm.items()
            if info["busy_time"] / makespan > 0.80 and len(vm_tasks[vm_id]) > 1
        ]
        underloaded = [
            vm_id for vm_id, info in per_vm.items()
            if info["busy_time"] / makespan < 0.25
        ]
        if not overloaded or not underloaded:
            break

        overloaded.sort(
            key=lambda vm_id: max(task.task_id for task in vm_tasks[vm_id]),
            reverse=True,
        )
        underloaded.sort(
            key=lambda vm_id: min((task.task_id for task in vm_tasks[vm_id]), default=0),
        )

        moved = False
        for source_vm_id in overloaded:
            source_tasks = sorted(vm_tasks[source_vm_id], key=lambda item: item.task_id, reverse=True)
            for target_vm_id in underloaded:
                target_capacity_limit = 0.80 * makespan
                target_busy = per_vm[target_vm_id]["busy_time"]
                for task in source_tasks:
                    candidate_busy = target_busy + (task.length_mi / vm_map[target_vm_id].mips)
                    if candidate_busy <= target_capacity_limit:
                        candidate_layout = clone_task_map(vm_tasks)
                        candidate_layout[source_vm_id].remove(task)
                        candidate_layout[target_vm_id].append(task)
                        candidate_migrations = [*migrations, (task.task_id, source_vm_id, target_vm_id)]
                        candidate_schedule = _rebuild_schedule(candidate_layout, vm_map, candidate_migrations)
                        candidate_metrics = compute_metrics(candidate_schedule, sorted_vms)
                        current_metrics = compute_metrics(current_schedule, sorted_vms)
                        if candidate_metrics["makespan"] <= current_metrics["makespan"] * 1.05:
                            vm_tasks = candidate_layout
                            migrations = candidate_migrations
                            moved = True
                            break
                if moved:
                    break
            if moved:
                break
        if not moved:
            break

    return _rebuild_schedule(vm_tasks, vm_map, migrations)


def run_paper1_algorithm(num_tasks: int, seed: int) -> tuple[list[ScheduledTask], list[VM]]:
    tasks = generate_workload(num_tasks=num_tasks, seed=seed)
    vms = default_vms()
    return schedule_paper1(tasks, vms), vms
