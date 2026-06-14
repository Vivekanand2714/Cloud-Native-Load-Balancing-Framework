from __future__ import annotations

from dataclasses import dataclass
from typing import List


@dataclass
class DataNode:
    node_id: str
    disk_space_gb: float
    failure_probability: float
    used_space_gb: float = 0.0

    @property
    def availability(self) -> float:
        return 1.0 - self.failure_probability

    @property
    def residual_space_gb(self) -> float:
        return self.disk_space_gb - self.used_space_gb

    @property
    def weight(self) -> float:
        return self.residual_space_gb * self.availability

    def utilization_pct(self) -> float:
        return (self.used_space_gb / self.disk_space_gb) * 100 if self.disk_space_gb else 0.0


def calculate_replica_count(expected_availability: float, failure_probabilities: List[float]) -> int:
    average_failure = sum(failure_probabilities) / len(failure_probabilities)
    replica_count = 1
    while 1.0 - (average_failure**replica_count) < expected_availability:
        replica_count += 1
    return replica_count


def choose_largest_nodes(nodes: List[DataNode], replica_count: int, block_size_gb: float) -> List[DataNode]:
    working_nodes = [node for node in nodes if block_size_gb < node.residual_space_gb]
    selected: List[DataNode] = []
    while len(selected) < replica_count and working_nodes:
        best_node = max(working_nodes, key=lambda item: (item.weight, item.residual_space_gb, item.availability))
        selected.append(best_node)
        working_nodes.remove(best_node)
    return selected


def run_binary_weighted_tree_simulation(
    disk_spaces_gb: List[float],
    failure_probabilities: List[float],
    block_sizes_gb: List[float],
    expected_availability: float = 0.99,
) -> dict:
    nodes = [
        DataNode(
            node_id=f"D{i + 1}",
            disk_space_gb=disk_spaces_gb[i],
            failure_probability=failure_probabilities[i],
        )
        for i in range(len(disk_spaces_gb))
    ]

    replica_count = calculate_replica_count(expected_availability, failure_probabilities)
    placement_rows = []

    for idx, block_size in enumerate(block_sizes_gb, start=1):
        selected_nodes = choose_largest_nodes(nodes, replica_count=replica_count, block_size_gb=block_size)
        for node in selected_nodes:
            node.used_space_gb += block_size
        placement_rows.append(
            {
                "block_id": f"B{idx}",
                "block_size_gb": block_size,
                "selected_nodes": ", ".join(node.node_id for node in selected_nodes),
            }
        )

    utilizations = [node.utilization_pct() for node in nodes]
    return {
        "algorithm": "Paper3-BinaryWeightedTree",
        "domain": "storage-placement",
        "total_blocks": len(block_sizes_gb),
        "replica_factor": replica_count,
        "average_server_utilization_pct": round(sum(utilizations) / len(utilizations), 2),
        "max_server_utilization_pct": round(max(utilizations), 2),
        "min_server_utilization_pct": round(min(utilizations), 2),
        "server_rows": [
            {
                "node_id": node.node_id,
                "disk_space_gb": node.disk_space_gb,
                "failure_probability": node.failure_probability,
                "availability": round(node.availability, 4),
                "used_space_gb": round(node.used_space_gb, 3),
                "residual_space_gb": round(node.residual_space_gb, 3),
                "weight": round(node.weight, 3),
                "utilization_pct": round(node.utilization_pct(), 2),
            }
            for node in nodes
        ],
        "placement_rows": placement_rows,
    }
