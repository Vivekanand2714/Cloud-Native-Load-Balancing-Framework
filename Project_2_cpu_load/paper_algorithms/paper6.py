from __future__ import annotations

import math
from typing import List, Sequence

from .core import ScheduledTask, Task, VM, default_vms, generate_workload, schedule_on_vm


def _poisson_probability(k: int, lam: float) -> float:
    return (math.exp(-lam) * (lam ** k)) / math.factorial(k)


def schedule_paper6(tasks: Sequence[Task], vms: Sequence[VM]) -> List[ScheduledTask]:
    # Paper6:
    # - compute arrival rate with Poisson model
    # - estimate current server capacity / queue state
    # - assign incoming load to first available server with minimum processing time
    # - keep already assigned loads in place
    ready_times = {vm.vm_id: 0.0 for vm in vms}
    schedule: List[ScheduledTask] = []
    ordered_tasks = sorted(tasks, key=lambda item: (item.arrival_time, item.task_id))
    total_window = max(1.0, ordered_tasks[-1].arrival_time if ordered_tasks else 1.0)
    lam = len(ordered_tasks) / total_window

    for task in ordered_tasks:
        candidate_rows: List[tuple[float, VM]] = []
        for vm in vms:
            queue_size = sum(1 for item in schedule if item.vm.vm_id == vm.vm_id and item.finish_time > task.arrival_time)
            arrival_probability = _poisson_probability(queue_size, lam)
            processing_time = task.length_mi / vm.mips
            can_accept = ready_times[vm.vm_id] <= task.arrival_time or arrival_probability < 0.60
            if can_accept:
                candidate_rows.append((processing_time + max(0.0, ready_times[vm.vm_id] - task.arrival_time), vm))

        if candidate_rows:
            _, selected_vm = min(candidate_rows, key=lambda item: (item[0], item[1].vm_id))
        else:
            selected_vm = min(vms, key=lambda item: ready_times[item.vm_id])

        scheduled = schedule_on_vm(task, selected_vm, ready_times[selected_vm.vm_id])
        ready_times[selected_vm.vm_id] = scheduled.finish_time
        schedule.append(scheduled)

    return schedule


def run_paper6_algorithm(num_tasks: int, seed: int) -> tuple[list[ScheduledTask], list[VM]]:
    tasks = generate_workload(num_tasks=num_tasks, seed=seed)
    vms = default_vms()
    return schedule_paper6(tasks, vms), vms
