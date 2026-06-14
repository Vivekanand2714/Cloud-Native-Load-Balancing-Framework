from __future__ import annotations

from pathlib import Path

import pandas as pd

from paper1.cdlb_algorithm import run_cdlb_simulation
from paper1.ddlb_algorithm import run_ddlb_simulation
from paper2.private_cloud_algorithm import run_private_cloud_simulation
from paper3.binary_weighted_tree_algorithm import run_binary_weighted_tree_simulation
from my_algorithm.novel_storage_balancer import run_stamp_vm_simulation


OUTPUT_FILE = Path("comparison_results.xlsx")


def _requests_pattern(total_requests: int, ticks: int) -> list[int]:
    base = total_requests // ticks
    extra = total_requests % ticks
    return [base + (1 if tick < extra else 0) for tick in range(ticks)]


def _build_stamp_vm_inputs() -> dict:
    """
    6 VM-backed storage nodes comparable in total capacity to the paper workloads.
    Each node: 80 GB disk (matching Paper 3), varied CPU/memory/power starting states.
    30 storage requests covering a range of sizes, I/O intensities, and deadlines.
    """
    node_specs = [
        {"node_id": "VM-N1", "vm_capacity": 12, "active_vms": 3,
         "cpu_utilization": 0.30, "memory_utilization": 0.28, "power_utilization": 0.25,
         "storage_capacity_gb": 80.0, "used_storage_gb": 12.0,
         "base_latency_ms": 7.0, "bandwidth_gbps": 5.0,
         "idle_power_watts": 110.0, "max_power_watts": 300.0},
        {"node_id": "VM-N2", "vm_capacity": 12, "active_vms": 4,
         "cpu_utilization": 0.42, "memory_utilization": 0.38, "power_utilization": 0.35,
         "storage_capacity_gb": 80.0, "used_storage_gb": 18.0,
         "base_latency_ms": 8.0, "bandwidth_gbps": 4.5,
         "idle_power_watts": 120.0, "max_power_watts": 310.0},
        {"node_id": "VM-N3", "vm_capacity": 12, "active_vms": 5,
         "cpu_utilization": 0.55, "memory_utilization": 0.50, "power_utilization": 0.48,
         "storage_capacity_gb": 80.0, "used_storage_gb": 24.0,
         "base_latency_ms": 9.5, "bandwidth_gbps": 4.0,
         "idle_power_watts": 130.0, "max_power_watts": 330.0},
        {"node_id": "VM-N4", "vm_capacity": 12, "active_vms": 2,
         "cpu_utilization": 0.20, "memory_utilization": 0.18, "power_utilization": 0.18,
         "storage_capacity_gb": 80.0, "used_storage_gb": 8.0,
         "base_latency_ms": 6.5, "bandwidth_gbps": 5.5,
         "idle_power_watts": 105.0, "max_power_watts": 290.0},
        {"node_id": "VM-N5", "vm_capacity": 12, "active_vms": 6,
         "cpu_utilization": 0.62, "memory_utilization": 0.58, "power_utilization": 0.55,
         "storage_capacity_gb": 80.0, "used_storage_gb": 30.0,
         "base_latency_ms": 10.0, "bandwidth_gbps": 3.8,
         "idle_power_watts": 135.0, "max_power_watts": 340.0},
        {"node_id": "VM-N6", "vm_capacity": 12, "active_vms": 4,
         "cpu_utilization": 0.38, "memory_utilization": 0.35, "power_utilization": 0.32,
         "storage_capacity_gb": 80.0, "used_storage_gb": 16.0,
         "base_latency_ms": 8.5, "bandwidth_gbps": 4.2,
         "idle_power_watts": 115.0, "max_power_watts": 305.0},
    ]
    request_specs = [
        {"request_id": f"R{i}", "size_gb": sz, "cpu_demand": cpu,
         "memory_demand": mem, "io_intensity": io,
         "deadline_ms": dl, "ttl_hours": ttl}
        for i, (sz, cpu, mem, io, dl, ttl) in enumerate([
            (0.8,  0.05, 0.04, 0.40, 9000.0,  6.0),
            (1.2,  0.07, 0.06, 0.55, 12000.0, 10.0),
            (0.6,  0.04, 0.03, 0.35, 7000.0,  4.0),
            (1.0,  0.06, 0.05, 0.50, 10000.0, 8.0),
            (0.9,  0.05, 0.04, 0.45, 8500.0,  5.0),
            (1.1,  0.07, 0.06, 0.60, 11000.0, 9.0),
            (0.7,  0.04, 0.03, 0.38, 7500.0,  4.5),
            (0.5,  0.03, 0.03, 0.30, 6000.0,  3.0),
            (1.3,  0.08, 0.07, 0.65, 13000.0, 12.0),
            (0.8,  0.05, 0.04, 0.42, 9000.0,  6.0),
            (1.5,  0.09, 0.08, 0.70, 15000.0, 14.0),
            (0.6,  0.04, 0.03, 0.36, 7000.0,  4.0),
            (1.0,  0.06, 0.05, 0.52, 10500.0, 8.5),
            (0.9,  0.05, 0.05, 0.47, 9000.0,  6.5),
            (1.2,  0.07, 0.06, 0.58, 12000.0, 10.0),
            (0.7,  0.04, 0.04, 0.40, 8000.0,  5.0),
            (1.4,  0.08, 0.07, 0.68, 14000.0, 13.0),
            (0.5,  0.03, 0.03, 0.32, 6500.0,  3.5),
            (1.1,  0.06, 0.06, 0.55, 11000.0, 9.0),
            (0.8,  0.05, 0.04, 0.43, 9000.0,  6.0),
            (1.3,  0.08, 0.07, 0.63, 13000.0, 11.0),
            (0.6,  0.04, 0.03, 0.37, 7200.0,  4.2),
            (1.0,  0.06, 0.05, 0.50, 10000.0, 8.0),
            (0.9,  0.05, 0.04, 0.46, 8800.0,  6.0),
            (1.2,  0.07, 0.06, 0.57, 12000.0, 10.0),
            (0.7,  0.04, 0.04, 0.39, 7800.0,  5.0),
            (1.5,  0.09, 0.08, 0.72, 15000.0, 15.0),
            (0.5,  0.03, 0.03, 0.31, 6200.0,  3.2),
            (1.1,  0.07, 0.06, 0.56, 11500.0, 9.5),
            (0.8,  0.05, 0.04, 0.44, 9200.0,  6.5),
        ], start=1)
    ]
    return {"node_specs": node_specs, "request_specs": request_specs, "rebalance_rounds": 2}


def main() -> None:
    # ── Paper 1 inputs ──────────────────────────────────────────────────────────
    paper1_cdlb_inputs = {
        "queue_thresholds": [10, 10, 20, 20, 30, 30],
        "service_rates": [5, 7, 9, 11, 13, 15],
        "requests_per_tick": _requests_pattern(total_requests=1200, ticks=15),
        "service_time_ms": 1000.0,
        "alpha_1": 0.5,
        "alpha_2": 0.5,
    }
    paper1_ddlb_inputs = {
        "queue_thresholds": [10, 10, 20, 20, 30, 30],
        "service_rates": [5, 7, 9, 11, 13, 15],
        "service_times": [1.5, 0.5, 1.0, 1.5, 0.5, 1.0],
        "requests_per_tick": _requests_pattern(total_requests=1200, ticks=15),
        "deadline_pattern": [2.0, 3.0, 4.0, 5.0],
        "service_time_ms": 1000.0,
    }
    # ── Paper 2 inputs ──────────────────────────────────────────────────────────
    paper2_inputs = {
        "capacities_gb": [8.0, 8.0, 8.0],
        "initial_utilized_gb": [2.4, 4.8, 1.6],
        "network_utilization": [0.35, 0.55, 0.25],
        "chunk_sizes_gb": [0.25, 0.4, 0.35, 0.5, 0.6, 0.2, 0.45, 0.3, 0.55, 0.25],
    }
    # ── Paper 3 inputs ──────────────────────────────────────────────────────────
    paper3_inputs = {
        "disk_spaces_gb": [80.0, 80.0, 80.0, 80.0, 80.0, 80.0],
        "failure_probabilities": [0.01, 0.01, 0.02, 0.02, 0.03, 0.04],
        "block_sizes_gb": [0.8, 1.2, 0.6, 1.0, 0.9, 1.1, 0.7, 0.5, 1.3, 0.8],
        "expected_availability": 0.99,
    }
    # ── STAMP-VM inputs ─────────────────────────────────────────────────────────
    stamp_vm_inputs = _build_stamp_vm_inputs()

    # ── Run all algorithms ──────────────────────────────────────────────────────
    cdlb_result = run_cdlb_simulation(**paper1_cdlb_inputs)
    ddlb_result = run_ddlb_simulation(**paper1_ddlb_inputs)
    private_cloud_result = run_private_cloud_simulation(**paper2_inputs)
    binary_tree_result = run_binary_weighted_tree_simulation(**paper3_inputs)
    stamp_vm_result = run_stamp_vm_simulation(**stamp_vm_inputs)

    # ── Summary sheet ───────────────────────────────────────────────────────────
    summary_rows = [
        {
            "algorithm": cdlb_result["algorithm"],
            "domain": cdlb_result["domain"],
            "workload_units": cdlb_result["total_requests"],
            "handled_units": cdlb_result["completed_requests"],
            "rejected_units": cdlb_result["total_requests"] - cdlb_result["completed_requests"],
            "delayed_or_migrated": cdlb_result["delayed_requests"],
            "redirected_or_migrated": cdlb_result["redirected_requests"],
            "overall_response_time_ms": cdlb_result["overall_response_time_ms"],
            "average_utilization_pct": cdlb_result["average_server_utilization_pct"],
            "max_utilization_pct": None,
            "average_pressure_score": None,
            "migrations": None,
        },
        {
            "algorithm": ddlb_result["algorithm"],
            "domain": ddlb_result["domain"],
            "workload_units": ddlb_result["total_requests"],
            "handled_units": ddlb_result["completed_requests"],
            "rejected_units": ddlb_result["total_requests"] - ddlb_result["completed_requests"],
            "delayed_or_migrated": ddlb_result["delayed_requests"],
            "redirected_or_migrated": ddlb_result["redirected_requests"],
            "overall_response_time_ms": ddlb_result["overall_response_time_ms"],
            "average_utilization_pct": ddlb_result["average_server_utilization_pct"],
            "max_utilization_pct": None,
            "average_pressure_score": None,
            "migrations": None,
        },
        {
            "algorithm": private_cloud_result["algorithm"],
            "domain": private_cloud_result["domain"],
            "workload_units": private_cloud_result["total_chunks"],
            "handled_units": private_cloud_result["total_chunks"] * private_cloud_result["replica_factor"],
            "rejected_units": 0,
            "delayed_or_migrated": 0,
            "redirected_or_migrated": private_cloud_result["migrations"],
            "overall_response_time_ms": None,
            "average_utilization_pct": private_cloud_result["average_server_utilization_pct"],
            "max_utilization_pct": private_cloud_result["max_server_utilization_pct"],
            "average_pressure_score": None,
            "migrations": private_cloud_result["migrations"],
        },
        {
            "algorithm": binary_tree_result["algorithm"],
            "domain": binary_tree_result["domain"],
            "workload_units": binary_tree_result["total_blocks"],
            "handled_units": binary_tree_result["total_blocks"] * binary_tree_result["replica_factor"],
            "rejected_units": 0,
            "delayed_or_migrated": 0,
            "redirected_or_migrated": 0,
            "overall_response_time_ms": None,
            "average_utilization_pct": binary_tree_result["average_server_utilization_pct"],
            "max_utilization_pct": binary_tree_result["max_server_utilization_pct"],
            "average_pressure_score": None,
            "migrations": 0,
        },
        {
            "algorithm": stamp_vm_result["algorithm"],
            "domain": stamp_vm_result["domain"],
            "workload_units": stamp_vm_result["total_requests"],
            "handled_units": stamp_vm_result["accepted_requests"],
            "rejected_units": stamp_vm_result["rejected_requests"],
            "delayed_or_migrated": 0,
            "redirected_or_migrated": stamp_vm_result["migrations"],
            "overall_response_time_ms": None,
            "average_utilization_pct": stamp_vm_result["average_storage_utilization_pct"],
            "max_utilization_pct": stamp_vm_result["max_storage_utilization_pct"],
            "average_pressure_score": stamp_vm_result["average_pressure_score"],
            "migrations": stamp_vm_result["migrations"],
        },
    ]


    # ── Input values sheet ──────────────────────────────────────────────────────
    input_rows = [
        {"algorithm": "Paper1-CDLB", "parameter": "queue_thresholds",
         "value": str(paper1_cdlb_inputs["queue_thresholds"]),
         "source_note": "Paper 1 testbed 1 configuration"},
        {"algorithm": "Paper1-CDLB", "parameter": "service_rates",
         "value": str(paper1_cdlb_inputs["service_rates"]),
         "source_note": "Paper 1 testbed 1 configuration"},
        {"algorithm": "Paper1-CDLB", "parameter": "requests_per_tick",
         "value": str(paper1_cdlb_inputs["requests_per_tick"]),
         "source_note": "Generated comparison workload totaling 1200 requests"},
        {"algorithm": "Paper1-DDLB", "parameter": "queue_thresholds",
         "value": str(paper1_ddlb_inputs["queue_thresholds"]),
         "source_note": "Paper 1 testbed 3 configuration"},
        {"algorithm": "Paper1-DDLB", "parameter": "service_rates",
         "value": str(paper1_ddlb_inputs["service_rates"]),
         "source_note": "Paper 1 testbed 3 configuration"},
        {"algorithm": "Paper1-DDLB", "parameter": "service_times",
         "value": str(paper1_ddlb_inputs["service_times"]),
         "source_note": "Paper 1 testbed 3 configuration"},
        {"algorithm": "Paper1-DDLB", "parameter": "deadline_pattern",
         "value": str(paper1_ddlb_inputs["deadline_pattern"]),
         "source_note": "Generated comparison workload"},
        {"algorithm": "Paper1-DDLB", "parameter": "requests_per_tick",
         "value": str(paper1_ddlb_inputs["requests_per_tick"]),
         "source_note": "Generated comparison workload totaling 1200 requests"},
        {"algorithm": "Paper2-PrivateCloud", "parameter": "capacities_gb",
         "value": str(paper2_inputs["capacities_gb"]),
         "source_note": "Paper 2 implementation uses 8 GB storage nodes"},
        {"algorithm": "Paper2-PrivateCloud", "parameter": "initial_utilized_gb",
         "value": str(paper2_inputs["initial_utilized_gb"]),
         "source_note": "Generated initial cluster state for rebalance test"},
        {"algorithm": "Paper2-PrivateCloud", "parameter": "network_utilization",
         "value": str(paper2_inputs["network_utilization"]),
         "source_note": "Generated initial cluster state for weight calculation"},
        {"algorithm": "Paper2-PrivateCloud", "parameter": "chunk_sizes_gb",
         "value": str(paper2_inputs["chunk_sizes_gb"]),
         "source_note": "Generated comparison workload"},
        {"algorithm": "Paper3-BinaryWeightedTree", "parameter": "disk_spaces_gb",
         "value": str(paper3_inputs["disk_spaces_gb"]),
         "source_note": "Paper 3 uses 80 GB data-node disks in analysis"},
        {"algorithm": "Paper3-BinaryWeightedTree", "parameter": "failure_probabilities",
         "value": str(paper3_inputs["failure_probabilities"]),
         "source_note": "Paper 3 experimental/analysis-style node probabilities"},
        {"algorithm": "Paper3-BinaryWeightedTree", "parameter": "block_sizes_gb",
         "value": str(paper3_inputs["block_sizes_gb"]),
         "source_note": "Generated comparison workload"},
        {"algorithm": "Paper3-BinaryWeightedTree", "parameter": "expected_availability",
         "value": str(paper3_inputs["expected_availability"]),
         "source_note": "Paper 3 sets expected availability to 0.99 in evaluation"},
        {"algorithm": "STAMP-VM", "parameter": "num_nodes",
         "value": str(len(stamp_vm_inputs["node_specs"])),
         "source_note": "6 VM-backed nodes, 80 GB each (matches Paper 3 disk size)"},
        {"algorithm": "STAMP-VM", "parameter": "num_requests",
         "value": str(len(stamp_vm_inputs["request_specs"])),
         "source_note": "30 storage requests with varied size, I/O, deadline, TTL"},
        {"algorithm": "STAMP-VM", "parameter": "rebalance_rounds",
         "value": str(stamp_vm_inputs["rebalance_rounds"]),
         "source_note": "Post-placement rebalance passes"},
    ]

    # ── Write Excel ─────────────────────────────────────────────────────────────
    with pd.ExcelWriter(OUTPUT_FILE, engine="openpyxl") as writer:
        pd.DataFrame(summary_rows).to_excel(writer, sheet_name="summary", index=False)
        pd.DataFrame(input_rows).to_excel(writer, sheet_name="input_values", index=False)
        pd.DataFrame(cdlb_result["server_rows"]).to_excel(writer, sheet_name="paper1_cdlb", index=False)
        pd.DataFrame(ddlb_result["server_rows"]).to_excel(writer, sheet_name="paper1_ddlb", index=False)
        pd.DataFrame(private_cloud_result["server_rows"]).to_excel(writer, sheet_name="paper2_nodes", index=False)
        pd.DataFrame(private_cloud_result["placement_rows"]).to_excel(writer, sheet_name="paper2_chunks", index=False)
        pd.DataFrame(binary_tree_result["server_rows"]).to_excel(writer, sheet_name="paper3_nodes", index=False)
        pd.DataFrame(binary_tree_result["placement_rows"]).to_excel(writer, sheet_name="paper3_blocks", index=False)
        pd.DataFrame(stamp_vm_result["server_rows"]).to_excel(writer, sheet_name="stamp_vm_nodes", index=False)
        pd.DataFrame(stamp_vm_result["placement_rows"]).to_excel(writer, sheet_name="stamp_vm_placements", index=False)

    print(f"Created {OUTPUT_FILE.resolve()}")


if __name__ == "__main__":
    main()
