from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List


@dataclass
class Chunk:
    chunk_id: str
    size_gb: float
    file_hash: str


@dataclass
class StorageNode:
    node_id: str
    capacity_gb: float
    utilized_gb: float
    network_utilization: float
    ip_address: str
    weight: float = 0.0
    ideal_load_gb: float = 0.0
    load_status: str = "normal"
    chunks: List[Chunk] = field(default_factory=list)

    @property
    def residual_space_gb(self) -> float:
        return self.capacity_gb - self.utilized_gb

    def load_ratio(self) -> float:
        return self.utilized_gb / self.capacity_gb if self.capacity_gb else 0.0


def _compute_weights(nodes: List[StorageNode], omega_1: float = 0.25, omega_2: float = 0.75) -> None:
    for node in nodes:
        node.weight = (omega_1 * node.network_utilization) + (omega_2 * (node.residual_space_gb / node.capacity_gb))


def data_placement(nodes: List[StorageNode], chunk: Chunk) -> List[StorageNode]:
    _compute_weights(nodes)
    sorted_nodes = sorted(nodes, key=lambda item: item.weight, reverse=True)
    selected = []
    for node in sorted_nodes:
        if chunk.size_gb < node.residual_space_gb and len(selected) < 2:
            selected.append(node)
    return selected


def load_rebalance(nodes: List[StorageNode], load_cluster_gb: float, delta: float = 0.2) -> tuple[list[StorageNode], list[StorageNode]]:
    overall_capacity = sum(node.capacity_gb for node in nodes)
    for node in nodes:
        node.ideal_load_gb = (load_cluster_gb / overall_capacity) * node.capacity_gb if overall_capacity else 0.0
        low_threshold = (1 - delta) * node.ideal_load_gb
        high_threshold = (1 + delta) * node.ideal_load_gb
        if node.utilized_gb < low_threshold:
            node.load_status = "low"
        elif node.utilized_gb > high_threshold:
            node.load_status = "high"
        else:
            node.load_status = "normal"

    light_nodes = sorted([node for node in nodes if node.load_status == "low"], key=lambda item: item.utilized_gb)
    heavy_nodes = sorted([node for node in nodes if node.load_status == "high"], key=lambda item: item.utilized_gb, reverse=True)
    return light_nodes, heavy_nodes


def data_migration(light_nodes: List[StorageNode], heavy_nodes: List[StorageNode], file_index: Dict[str, str]) -> int:
    migrations = 0
    for heavy in heavy_nodes:
        load_to_be_moved = max(0.0, heavy.utilized_gb - heavy.ideal_load_gb)
        if load_to_be_moved <= 0:
            continue

        for light in light_nodes:
            load_to_be_accepted = max(0.0, light.ideal_load_gb - light.utilized_gb)
            if load_to_be_accepted <= 0:
                continue

            moved_now = 0.0
            for chunk in list(heavy.chunks):
                if moved_now >= min(load_to_be_moved, load_to_be_accepted):
                    break
                if any(existing.file_hash == file_index[chunk.chunk_id] for existing in light.chunks):
                    continue
                if chunk.size_gb >= light.residual_space_gb:
                    continue
                heavy.chunks.remove(chunk)
                heavy.utilized_gb -= chunk.size_gb
                light.chunks.append(chunk)
                light.utilized_gb += chunk.size_gb
                moved_now += chunk.size_gb
                migrations += 1
    return migrations


def run_private_cloud_simulation(
    capacities_gb: List[float],
    initial_utilized_gb: List[float],
    network_utilization: List[float],
    chunk_sizes_gb: List[float],
) -> dict:
    nodes = [
        StorageNode(
            node_id=f"N{i + 1}",
            capacity_gb=capacities_gb[i],
            utilized_gb=initial_utilized_gb[i],
            network_utilization=network_utilization[i],
            ip_address=f"10.0.0.{i + 1}",
        )
        for i in range(len(capacities_gb))
    ]

    file_index: Dict[str, str] = {}
    placement_rows = []

    for idx, size_gb in enumerate(chunk_sizes_gb, start=1):
        chunk = Chunk(
            chunk_id=f"C{idx}",
            size_gb=size_gb,
            file_hash=f"F{((idx - 1) // 3) + 1}",
        )
        file_index[chunk.chunk_id] = chunk.file_hash
        selected_nodes = data_placement(nodes, chunk)
        for node in selected_nodes:
            node.chunks.append(chunk)
            node.utilized_gb += chunk.size_gb
        placement_rows.append(
            {
                "chunk_id": chunk.chunk_id,
                "chunk_size_gb": chunk.size_gb,
                "replica_nodes": ", ".join(node.node_id for node in selected_nodes),
            }
        )

    load_cluster = sum(node.utilized_gb for node in nodes)
    light_nodes, heavy_nodes = load_rebalance(nodes, load_cluster_gb=load_cluster)
    migrations = data_migration(light_nodes, heavy_nodes, file_index)

    utilizations = [node.load_ratio() * 100 for node in nodes]
    return {
        "algorithm": "Paper2-PrivateCloud",
        "domain": "storage-placement",
        "total_chunks": len(chunk_sizes_gb),
        "replica_factor": 2,
        "migrations": migrations,
        "average_server_utilization_pct": round(sum(utilizations) / len(utilizations), 2),
        "max_server_utilization_pct": round(max(utilizations), 2),
        "min_server_utilization_pct": round(min(utilizations), 2),
        "server_rows": [
            {
                "node_id": node.node_id,
                "capacity_gb": node.capacity_gb,
                "initial_network_utilization": node.network_utilization,
                "utilized_gb": round(node.utilized_gb, 3),
                "residual_gb": round(node.residual_space_gb, 3),
                "weight": round(node.weight, 6),
                "ideal_load_gb": round(node.ideal_load_gb, 3),
                "load_status": node.load_status,
                "utilization_pct": round(node.load_ratio() * 100, 2),
            }
            for node in nodes
        ],
        "placement_rows": placement_rows,
    }
