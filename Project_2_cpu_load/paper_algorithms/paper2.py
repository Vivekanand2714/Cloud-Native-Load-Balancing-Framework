from __future__ import annotations

from collections import deque
from typing import Deque, Dict, List, Sequence

from .core import ScheduledTask, Task, VM, default_vms, generate_workload, schedule_on_vm


def schedule_paper2(tasks: Sequence[Task], vms: Sequence[VM]) -> List[ScheduledTask]:
    # Paper2 algorithm steps:
    # 1. Maintain VM symbol table with status BUSY/AVAILABLE.
    # 2. Datacenter controller sends query to VmLoadBalancer.
    # 3. Parse allocation table top to bottom.
    # 4. Count active load for all VMs.
    # 5. Return least-loaded available VM.
    # 6. If no VM is found, queue the request.
    ready_times = {vm.vm_id: 0.0 for vm in vms}
    allocation_status = {vm.vm_id: "AVAILABLE" for vm in vms}
    histories: Dict[int, List[ScheduledTask]] = {vm.vm_id: [] for vm in vms}
    waiting_queue: Deque[Task] = deque()
    schedule: List[ScheduledTask] = []
    tasks_by_arrival = sorted(tasks, key=lambda item: (item.arrival_time, item.task_id))

    pending = deque(tasks_by_arrival)
    while pending or waiting_queue:
        if waiting_queue and (not pending or waiting_queue[0].arrival_time <= pending[0].arrival_time):
            task = waiting_queue.popleft()
        else:
            task = pending.popleft()

        for vm in vms:
            allocation_status[vm.vm_id] = "AVAILABLE" if ready_times[vm.vm_id] <= task.arrival_time else "BUSY"

        available_vms = [vm for vm in vms if allocation_status[vm.vm_id] == "AVAILABLE"]
        if not available_vms:
            earliest_vm = min(vms, key=lambda item: ready_times[item.vm_id])
            queued_task = Task(
                task_id=task.task_id,
                length_mi=task.length_mi,
                arrival_time=ready_times[earliest_vm.vm_id],
                bandwidth_mb=task.bandwidth_mb,
                ram_requirement_mb=task.ram_requirement_mb,
                cpu_requirement=task.cpu_requirement,
            )
            waiting_queue.append(queued_task)
            continue

        least_loaded_vm = min(
            available_vms,
            key=lambda vm: (
                len(histories[vm.vm_id]),
                ready_times[vm.vm_id],
                vm.vm_id,
            ),
        )
        scheduled = schedule_on_vm(task, least_loaded_vm, ready_times[least_loaded_vm.vm_id])
        ready_times[least_loaded_vm.vm_id] = scheduled.finish_time
        histories[least_loaded_vm.vm_id].append(scheduled)
        allocation_status[least_loaded_vm.vm_id] = "BUSY"
        schedule.append(scheduled)

    return schedule


def run_paper2_algorithm(num_tasks: int, seed: int) -> tuple[list[ScheduledTask], list[VM]]:
    tasks = generate_workload(num_tasks=num_tasks, seed=seed)
    vms = default_vms()
    return schedule_paper2(tasks, vms), vms
