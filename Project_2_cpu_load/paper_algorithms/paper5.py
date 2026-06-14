from __future__ import annotations

from typing import List, Sequence

from .core import ScheduledTask, Task, VM, default_vms, generate_workload, schedule_on_vm


def _min_max_scale(x: float, xmin: float, xmax: float, ymin: float, ymax: float) -> float:
    if xmax == xmin:
        return ymin
    return ((x - xmin) / (xmax - xmin)) * (ymax - ymin) + ymin


def schedule_paper5(tasks: Sequence[Task], vms: Sequence[VM]) -> List[ScheduledTask]:
    # Paper5 SBDLB:
    # - exclude VMs above task threshold
    # - normalize task length into resource ranges
    # - if VM lacks enough resources -> score = -1
    # - else score = availableMIPS + availableRAM + availableBW
    ready_times = {vm.vm_id: 0.0 for vm in vms}
    vm_task_counts = {vm.vm_id: 0 for vm in vms}
    schedule: List[ScheduledTask] = []

    task_lengths = [task.length_mi for task in tasks] or [1]
    vm_mips = [vm.mips for vm in vms]
    vm_ram = [vm.ram_mb for vm in vms]
    vm_bw = [vm.bandwidth_mbps for vm in vms]
    max_task_threshold = max(1, len(tasks) // max(1, len(vms)))

    for task in sorted(tasks, key=lambda item: (item.arrival_time, item.task_id)):
        best_vm = None
        best_score = -1.0
        normalized_mips = _min_max_scale(task.length_mi, min(task_lengths), max(task_lengths), min(vm_mips), max(vm_mips))
        normalized_ram = _min_max_scale(task.length_mi, min(task_lengths), max(task_lengths), min(vm_ram), max(vm_ram))
        normalized_bw = _min_max_scale(task.length_mi, min(task_lengths), max(task_lengths), min(vm_bw), max(vm_bw))

        for vm in vms:
            if vm_task_counts[vm.vm_id] >= max_task_threshold:
                continue
            available_mips = max(0.0, vm.mips - max(0.0, ready_times[vm.vm_id] - task.arrival_time))
            available_ram = vm.ram_mb
            available_bw = vm.bandwidth_mbps
            if available_mips < normalized_mips or available_ram < normalized_ram or available_bw < normalized_bw:
                score = -1.0
            else:
                score = available_mips + available_ram + available_bw
            if score > best_score:
                best_score = score
                best_vm = vm

        if best_vm is None:
            best_vm = min(vms, key=lambda item: ready_times[item.vm_id])

        scheduled = schedule_on_vm(task, best_vm, ready_times[best_vm.vm_id])
        ready_times[best_vm.vm_id] = scheduled.finish_time
        vm_task_counts[best_vm.vm_id] += 1
        schedule.append(scheduled)

    return schedule


def run_paper5_algorithm(num_tasks: int, seed: int) -> tuple[list[ScheduledTask], list[VM]]:
    tasks = generate_workload(num_tasks=num_tasks, seed=seed)
    vms = [
        VM(vm_id=1, mips=500, bandwidth_mbps=1000, ram_mb=1024, cpu_cores=1, node_id=1, cluster_id=1),
        VM(vm_id=2, mips=650, bandwidth_mbps=1200, ram_mb=1024, cpu_cores=1, node_id=1, cluster_id=2),
        VM(vm_id=3, mips=800, bandwidth_mbps=1500, ram_mb=2048, cpu_cores=2, node_id=2, cluster_id=1),
        VM(vm_id=4, mips=900, bandwidth_mbps=1800, ram_mb=2048, cpu_cores=2, node_id=2, cluster_id=2),
        VM(vm_id=5, mips=1000, bandwidth_mbps=2000, ram_mb=2048, cpu_cores=2, node_id=3, cluster_id=1),
    ]
    return schedule_paper5(tasks, vms), vms
