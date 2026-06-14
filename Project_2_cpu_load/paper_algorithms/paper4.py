from __future__ import annotations

from typing import Dict, List, Sequence

from .core import ScheduledTask, Task, VM, generate_workload, paper4_vms, schedule_on_vm


def schedule_paper4(tasks: Sequence[Task], vms: Sequence[VM]) -> List[ScheduledTask]:
    # Paper4 algorithm:
    # 1. Select node with minimum counter value.
    # 2. Assign request to selected node.
    # 3. Select data center of that node with minimum counter value.
    # 4. Assign request to selected data center.
    # 5. Increase counters.
    # 6. Execute request.
    # 7. Decrease counters when request completes.
    ready_times = {vm.vm_id: 0.0 for vm in vms}
    node_counters: Dict[int, int] = {}
    cluster_counters: Dict[int, int] = {}
    schedule: List[ScheduledTask] = []

    for vm in vms:
        node_counters.setdefault(vm.node_id, 0)
        cluster_counters[vm.vm_id] = 0

    def refresh_counters(current_time: float) -> None:
        for vm in vms:
            active_count = 0
            for item in schedule:
                if item.vm.vm_id == vm.vm_id and item.start_time <= current_time < item.finish_time:
                    active_count += 1
            cluster_counters[vm.vm_id] = active_count
        for node_id in list(node_counters):
            node_counters[node_id] = sum(cluster_counters[vm.vm_id] for vm in vms if vm.node_id == node_id)

    for task in sorted(tasks, key=lambda item: (item.arrival_time, item.task_id)):
        refresh_counters(task.arrival_time)
        selected_node_id = min(node_counters, key=lambda node_id: (node_counters[node_id], node_id))
        node_vms = [vm for vm in vms if vm.node_id == selected_node_id]
        selected_vm = min(node_vms, key=lambda vm: (cluster_counters[vm.vm_id], vm.cluster_id, vm.vm_id))
        cluster_counters[selected_vm.vm_id] += 1
        node_counters[selected_node_id] += 1
        scheduled = schedule_on_vm(task, selected_vm, ready_times[selected_vm.vm_id])
        ready_times[selected_vm.vm_id] = scheduled.finish_time
        schedule.append(scheduled)

    return schedule


def run_paper4_algorithm(num_tasks: int, seed: int) -> tuple[list[ScheduledTask], list[VM]]:
    tasks = generate_workload(num_tasks=num_tasks, seed=seed)
    vms = paper4_vms()
    return schedule_paper4(tasks, vms), vms
