from __future__ import annotations

from pathlib import Path
import sys

from openpyxl import Workbook
from openpyxl.styles import Font

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from paper_algorithms.core import compute_metrics
from paper_algorithms.paper1 import schedule_paper1
from paper_algorithms.paper2 import schedule_paper2
from paper_algorithms.paper4 import schedule_paper4
from paper_algorithms.paper5 import schedule_paper5
from paper_algorithms.paper6 import schedule_paper6

from project_algorithm import ProjectConfig, project_vms, shared_workload, schedule_project_algorithm


OUTPUT_FILE = Path("project_vs_papers_comparison.xlsx")


def autosize_worksheet(ws) -> None:
    for column_cells in ws.columns:
        length = max(len(str(cell.value)) if cell.value is not None else 0 for cell in column_cells)
        ws.column_dimensions[column_cells[0].column_letter].width = min(max(length + 2, 12), 28)


def main() -> None:
    config = ProjectConfig()
    vms = project_vms()
    tasks = shared_workload(config)

    algorithms = {
        "paper1": schedule_paper1,
        "paper2": schedule_paper2,
        "paper4": schedule_paper4,
        "paper5": schedule_paper5,
        "paper6": schedule_paper6,
        "project_amrlb": schedule_project_algorithm,
    }

    workbook = Workbook()
    summary = workbook.active
    summary.title = "Summary"
    headers = [
        "algorithm",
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
    summary.append(headers)
    for cell in summary[1]:
        cell.font = Font(bold=True)

    for name, scheduler in algorithms.items():
        schedule = scheduler(tasks, vms)
        metrics = compute_metrics(schedule, vms)
        summary.append(
            [
                name,
                config.num_tasks,
                config.seed,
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

        ws = workbook.create_sheet(title=name[:31].upper())
        ws.append(["algorithm", name])
        ws.append(["tasks", config.num_tasks])
        ws.append(["seed", config.seed])
        ws.append([])
        ws.append(["metric", "value"])
        ws["A5"].font = Font(bold=True)
        ws["B5"].font = Font(bold=True)
        for key, value in metrics.items():
            ws.append([key, value])

        ws.append([])
        header_row = ws.max_row + 1
        ws.append(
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
        for cell in ws[header_row]:
            cell.font = Font(bold=True)
        for item in sorted(schedule, key=lambda row: row.task.task_id):
            ws.append(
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
        autosize_worksheet(ws)

    autosize_worksheet(summary)
    workbook.save(OUTPUT_FILE)
    print(f"Created {OUTPUT_FILE.resolve()}")


if __name__ == "__main__":
    main()
