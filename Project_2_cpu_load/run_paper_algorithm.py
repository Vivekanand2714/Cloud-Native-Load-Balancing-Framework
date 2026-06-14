from __future__ import annotations

import argparse

from paper_algorithms import PAPER_ALGORITHMS
from paper_algorithms.core import compute_metrics, print_metrics, print_task_preview, print_vm_preview


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run one paper algorithm at a time")
    parser.add_argument("--paper", required=True, choices=sorted(PAPER_ALGORITHMS.keys()), help="Paper algorithm to run")
    parser.add_argument("--tasks", type=int, default=40, help="Number of tasks")
    parser.add_argument("--seed", type=int, default=7, help="Random seed")
    parser.add_argument("--preview", action="store_true", help="Show VM and task preview")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    schedule, vms = PAPER_ALGORITHMS[args.paper](num_tasks=args.tasks, seed=args.seed)

    if args.preview:
        print_vm_preview(vms)
        tasks = sorted((item.task for item in schedule), key=lambda task: task.task_id)
        print_task_preview(tasks)

    metrics = compute_metrics(schedule, vms)
    print_metrics(args.paper, metrics)

    print("Sample assignments")
    for item in sorted(schedule, key=lambda row: row.task.task_id)[:10]:
        print(
            f"  T{item.task.task_id} -> VM{item.vm.vm_id} "
            f"start={item.start_time:.3f} finish={item.finish_time:.3f} migration={item.migration_delay:.3f}"
        )


if __name__ == "__main__":
    main()
