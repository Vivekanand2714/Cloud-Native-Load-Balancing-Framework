from __future__ import annotations

from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Font

from paper_algorithms import PAPER_ALGORITHMS
from paper_algorithms.core import compute_metrics


OUTPUT_FILE = Path("paper_comparison_results.xlsx")
NUM_TASKS = 40
SEED = 7


def autosize_worksheet(ws) -> None:
    for column_cells in ws.columns:
        length = max(len(str(cell.value)) if cell.value is not None else 0 for cell in column_cells)
        ws.column_dimensions[column_cells[0].column_letter].width = min(max(length + 2, 12), 28)


def main() -> None:
    workbook = Workbook()
    summary = workbook.active
    summary.title = "Summary"

    summary_headers = [
        "paper",
        "tasks",
        "seed",
        "makespan",
        "avg_response_time",
        "avg_waiting_time",
        "avg_execution_time",
        "throughput",
        "avg_utilization",
        "load_balance_stddev",
        "migration_overhead",
    ]
    summary.append(summary_headers)
    for cell in summary[1]:
        cell.font = Font(bold=True)

    for paper_name in sorted(PAPER_ALGORITHMS.keys()):
        schedule, vms = PAPER_ALGORITHMS[paper_name](num_tasks=NUM_TASKS, seed=SEED)
        metrics = compute_metrics(schedule, vms)

        summary.append(
            [
                paper_name,
                NUM_TASKS,
                SEED,
                metrics["makespan"],
                metrics["avg_response_time"],
                metrics["avg_waiting_time"],
                metrics["avg_execution_time"],
                metrics["throughput"],
                metrics["avg_utilization"],
                metrics["load_balance_stddev"],
                metrics["migration_overhead"],
            ]
        )

        details = workbook.create_sheet(title=paper_name.upper())
        details.append(["paper", paper_name])
        details.append(["tasks", NUM_TASKS])
        details.append(["seed", SEED])
        details.append([])
        details.append(["metric", "value"])
        details["A5"].font = Font(bold=True)
        details["B5"].font = Font(bold=True)
        for key, value in metrics.items():
            details.append([key, value])

        details.append([])
        assignment_header_row = details.max_row + 1
        details.append(
            [
                "task_id",
                "vm_id",
                "start_time",
                "finish_time",
                "response_time",
                "waiting_time",
                "execution_time",
                "migration_delay",
            ]
        )
        for cell in details[assignment_header_row]:
            cell.font = Font(bold=True)

        for item in sorted(schedule, key=lambda row: row.task.task_id):
            details.append(
                [
                    item.task.task_id,
                    item.vm.vm_id,
                    item.start_time,
                    item.finish_time,
                    item.response_time,
                    item.waiting_time,
                    item.execution_time,
                    item.migration_delay,
                ]
            )

        autosize_worksheet(details)

    autosize_worksheet(summary)
    workbook.save(OUTPUT_FILE)
    print(f"Created {OUTPUT_FILE.resolve()}")


if __name__ == "__main__":
    main()
