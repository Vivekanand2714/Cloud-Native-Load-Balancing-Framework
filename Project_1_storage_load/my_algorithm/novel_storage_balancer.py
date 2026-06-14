from __future__ import annotations

from dataclasses import dataclass, field
from typing import List


def _clamp(value: float, low: float = 0.0, high: float = 1.0) -> float:
    return max(low, min(high, value))


@dataclass
class StorageRequest:
    request_id: str
    size_gb: float
    cpu_demand: float
    memory_demand: float
    io_intensity: float
    deadline_ms: float
    ttl_hours: float


@dataclass
class StoredObject:
    request_id: str
    size_gb: float
    cpu_reserved: float
    memory_reserved: float
    io_intensity: float
    deadline_ms: float
    ttl_hours: float
    placement_tick: int


@dataclass
class VMStorageNode:
    node_id: str
    vm_capacity: int
    active_vms: int
    cpu_utilization: float
    memory_utilization: float
    power_utilization: float
    storage_capacity_gb: float
    used_storage_gb: float
    base_latency_ms: float
    bandwidth_gbps: float
    idle_power_watts: float
    max_power_watts: float
    objects: List[StoredObject] = field(default_factory=list)
    placements: int = 0
    migrations_in: int = 0
    migrations_out: int = 0

    @property
    def free_storage_gb(self) -> float:
        return self.storage_capacity_gb - self.used_storage_gb

    @property
    def vm_ratio(self) -> float:
        return self.active_vms / self.vm_capacity if self.vm_capacity else 1.0

    @property
    def storage_ratio(self) -> float:
        return self.used_storage_gb / self.storage_capacity_gb if self.storage_capacity_gb else 1.0

    def projected_vm_ratio(self) -> float:
        return (self.active_vms + 1) / self.vm_capacity if self.vm_capacity else 1.0

    def projected_cpu_ratio(self, request: StorageRequest) -> float:
        return _clamp(self.cpu_utilization + request.cpu_demand)

    def projected_memory_ratio(self, request: StorageRequest) -> float:
        return _clamp(self.memory_utilization + request.memory_demand)

    def projected_storage_ratio(self, request: StorageRequest) -> float:
        if not self.storage_capacity_gb:
            return 1.0
        return _clamp((self.used_storage_gb + request.size_gb) / self.storage_capacity_gb)

    def projected_power_ratio(self, request: StorageRequest) -> float:
        delta = (0.35 * request.cpu_demand) + (0.25 * request.memory_demand) + (0.15 * request.io_intensity)
        return _clamp(self.power_utilization + delta)

    def projected_service_time_ms(self, request: StorageRequest) -> float:
        transfer_ms = (request.size_gb * 8_000) / max(self.bandwidth_gbps, 0.1)
        contention = (
            0.30 * self.projected_cpu_ratio(request)
            + 0.25 * self.projected_memory_ratio(request)
            + 0.20 * self.projected_power_ratio(request)
            + 0.15 * self.projected_storage_ratio(request)
            + 0.10 * self.projected_vm_ratio()
        )
        io_delay_ms = request.io_intensity * 120.0 * (1.0 + contention)
        return self.base_latency_ms + transfer_ms + io_delay_ms

    def composite_pressure(self) -> float:
        return (
            0.22 * self.vm_ratio
            + 0.20 * self.cpu_utilization
            + 0.18 * self.memory_utilization
            + 0.17 * self.power_utilization
            + 0.18 * self.storage_ratio
            + 0.05 * _clamp(self.base_latency_ms / 50.0)
        )


def _temporal_score(node: VMStorageNode, request: StorageRequest) -> float:
    projected_time = node.projected_service_time_ms(request)
    if request.deadline_ms <= 0:
        return 0.0
    return _clamp(1.0 - (projected_time / request.deadline_ms))


def _energy_score(node: VMStorageNode, request: StorageRequest) -> float:
    projected_ratio = node.projected_power_ratio(request)
    projected_power = node.idle_power_watts + (node.max_power_watts - node.idle_power_watts) * projected_ratio
    delta_power = max(1.0, projected_power - (node.idle_power_watts + (node.max_power_watts - node.idle_power_watts) * node.power_utilization))
    useful_work = request.size_gb + (2.0 * request.io_intensity)
    return _clamp(useful_work / (useful_work + delta_power / 100.0))


def _headroom_score(node: VMStorageNode, request: StorageRequest) -> float:
    headrooms = [
        1.0 - node.projected_vm_ratio(),
        1.0 - node.projected_cpu_ratio(request),
        1.0 - node.projected_memory_ratio(request),
        1.0 - node.projected_power_ratio(request),
        1.0 - node.projected_storage_ratio(request),
    ]
    return sum(max(0.0, item) for item in headrooms) / len(headrooms)


def _stability_score(node: VMStorageNode, request: StorageRequest) -> float:
    pressure = (
        0.22 * node.projected_vm_ratio()
        + 0.20 * node.projected_cpu_ratio(request)
        + 0.18 * node.projected_memory_ratio(request)
        + 0.17 * node.projected_power_ratio(request)
        + 0.18 * node.projected_storage_ratio(request)
        + 0.05 * _clamp(node.projected_service_time_ms(request) / max(request.deadline_ms, 1.0))
    )
    return 1.0 - _clamp(pressure)


def _novel_score(node: VMStorageNode, request: StorageRequest) -> float:
    if request.size_gb > node.free_storage_gb:
        return -1.0
    if node.active_vms >= node.vm_capacity:
        return -1.0

    temporal = _temporal_score(node, request)
    energy = _energy_score(node, request)
    headroom = _headroom_score(node, request)
    stability = _stability_score(node, request)

    ttl_bonus = _clamp(request.ttl_hours / 24.0)
    return (
        0.30 * stability
        + 0.22 * headroom
        + 0.20 * temporal
        + 0.16 * energy
        + 0.07 * (1.0 - node.storage_ratio)
        + 0.05 * ttl_bonus
    )


def _apply_placement(node: VMStorageNode, request: StorageRequest, tick: int) -> None:
    node.active_vms += 1
    node.cpu_utilization = _clamp(node.cpu_utilization + request.cpu_demand)
    node.memory_utilization = _clamp(node.memory_utilization + request.memory_demand)
    node.power_utilization = node.projected_power_ratio(request)
    node.used_storage_gb += request.size_gb
    node.placements += 1
    node.objects.append(
        StoredObject(
            request_id=request.request_id,
            size_gb=request.size_gb,
            cpu_reserved=request.cpu_demand,
            memory_reserved=request.memory_demand,
            io_intensity=request.io_intensity,
            deadline_ms=request.deadline_ms,
            ttl_hours=request.ttl_hours,
            placement_tick=tick,
        )
    )


def _migration_priority(obj: StoredObject, current_tick: int) -> float:
    age = max(1, current_tick - obj.placement_tick + 1)
    age_factor = min(1.0, age / 6.0)
    urgency_penalty = max(0.1, 1.0 - (obj.deadline_ms / 20_000.0))
    return (0.55 * age_factor) + (0.30 * (obj.size_gb / 10.0)) + (0.15 * (1.0 - urgency_penalty))


def _make_request_from_object(obj: StoredObject) -> StorageRequest:
    return StorageRequest(
        request_id=obj.request_id,
        size_gb=obj.size_gb,
        cpu_demand=obj.cpu_reserved,
        memory_demand=obj.memory_reserved,
        io_intensity=obj.io_intensity,
        deadline_ms=obj.deadline_ms,
        ttl_hours=obj.ttl_hours,
    )


def _apply_removal(node: VMStorageNode, obj: StoredObject) -> None:
    node.active_vms = max(0, node.active_vms - 1)
    node.cpu_utilization = _clamp(node.cpu_utilization - obj.cpu_reserved)
    node.memory_utilization = _clamp(node.memory_utilization - obj.memory_reserved)
    node.power_utilization = _clamp(
        node.power_utilization - ((0.35 * obj.cpu_reserved) + (0.25 * obj.memory_reserved) + (0.15 * obj.io_intensity))
    )
    node.used_storage_gb = max(0.0, node.used_storage_gb - obj.size_gb)


def _rebalance(nodes: List[VMStorageNode], current_tick: int, threshold: float = 0.78) -> int:
    migrations = 0
    overloaded = [node for node in nodes if node.composite_pressure() >= threshold]

    for source in sorted(overloaded, key=lambda item: item.composite_pressure(), reverse=True):
        candidates = sorted(
            source.objects,
            key=lambda obj: _migration_priority(obj, current_tick),
            reverse=True,
        )
        for obj in candidates:
            request = _make_request_from_object(obj)
            targets = [node for node in nodes if node.node_id != source.node_id]
            if not targets:
                continue

            best_target = max(targets, key=lambda node: _novel_score(node, request))
            gain = _novel_score(best_target, request) - source.composite_pressure()
            migration_cost = (obj.size_gb * 0.04) + (obj.io_intensity * 0.08)

            if _novel_score(best_target, request) <= 0 or gain <= migration_cost:
                continue

            source.objects.remove(obj)
            _apply_removal(source, obj)
            source.migrations_out += 1
            _apply_placement(best_target, request, current_tick)
            best_target.migrations_in += 1
            migrations += 1

            if source.composite_pressure() < threshold:
                break

    return migrations


def run_stamp_vm_simulation(
    node_specs: List[dict],
    request_specs: List[dict],
    rebalance_rounds: int = 2,
) -> dict:
    """
    STAMP-VM: Spatio-Temporal Adaptive Multi-resource Placement for VM-backed Storage.

    This is a new heuristic proposed for this project. It is not copied from the
    existing paper implementations in the repository.
    """
    nodes = [
        VMStorageNode(
            node_id=spec["node_id"],
            vm_capacity=spec["vm_capacity"],
            active_vms=spec["active_vms"],
            cpu_utilization=spec["cpu_utilization"],
            memory_utilization=spec["memory_utilization"],
            power_utilization=spec["power_utilization"],
            storage_capacity_gb=spec["storage_capacity_gb"],
            used_storage_gb=spec["used_storage_gb"],
            base_latency_ms=spec["base_latency_ms"],
            bandwidth_gbps=spec["bandwidth_gbps"],
            idle_power_watts=spec["idle_power_watts"],
            max_power_watts=spec["max_power_watts"],
        )
        for spec in node_specs
    ]

    placement_rows = []
    rejected_requests = 0

    for tick, spec in enumerate(request_specs, start=1):
        request = StorageRequest(
            request_id=spec["request_id"],
            size_gb=spec["size_gb"],
            cpu_demand=spec["cpu_demand"],
            memory_demand=spec["memory_demand"],
            io_intensity=spec["io_intensity"],
            deadline_ms=spec["deadline_ms"],
            ttl_hours=spec["ttl_hours"],
        )

        ranked = sorted(nodes, key=lambda node: _novel_score(node, request), reverse=True)
        selected = ranked[0] if ranked and _novel_score(ranked[0], request) > 0 else None

        if selected is None:
            rejected_requests += 1
            placement_rows.append(
                {
                    "request_id": request.request_id,
                    "selected_node": "REJECTED",
                    "score": None,
                    "projected_time_ms": None,
                }
            )
            continue

        score = _novel_score(selected, request)
        projected_time = selected.projected_service_time_ms(request)
        _apply_placement(selected, request, tick)
        placement_rows.append(
            {
                "request_id": request.request_id,
                "selected_node": selected.node_id,
                "score": round(score, 6),
                "projected_time_ms": round(projected_time, 2),
            }
        )

    migrations = 0
    for round_index in range(rebalance_rounds):
        migrations += _rebalance(nodes, current_tick=len(request_specs) + round_index + 1)

    utilizations = [node.storage_ratio * 100 for node in nodes]
    pressures = [node.composite_pressure() for node in nodes]

    return {
        "algorithm": "STAMP-VM",
        "domain": "storage-load-balancing",
        "description": "VM-aware multi-resource storage balancer using VM, CPU, memory, time, power, and storage.",
        "total_requests": len(request_specs),
        "accepted_requests": len(request_specs) - rejected_requests,
        "rejected_requests": rejected_requests,
        "migrations": migrations,
        "average_storage_utilization_pct": round(sum(utilizations) / len(utilizations), 2),
        "max_storage_utilization_pct": round(max(utilizations), 2),
        "average_pressure_score": round(sum(pressures) / len(pressures), 4),
        "server_rows": [
            {
                "node_id": node.node_id,
                "vm_capacity": node.vm_capacity,
                "active_vms": node.active_vms,
                "cpu_utilization": round(node.cpu_utilization, 4),
                "memory_utilization": round(node.memory_utilization, 4),
                "power_utilization": round(node.power_utilization, 4),
                "used_storage_gb": round(node.used_storage_gb, 3),
                "free_storage_gb": round(node.free_storage_gb, 3),
                "storage_utilization_pct": round(node.storage_ratio * 100, 2),
                "pressure_score": round(node.composite_pressure(), 4),
                "placements": node.placements,
                "migrations_in": node.migrations_in,
                "migrations_out": node.migrations_out,
            }
            for node in nodes
        ],
        "placement_rows": placement_rows,
    }


if __name__ == "__main__":
    example_nodes = [
        {
            "node_id": "VM-N1",
            "vm_capacity": 12,
            "active_vms": 4,
            "cpu_utilization": 0.42,
            "memory_utilization": 0.38,
            "power_utilization": 0.35,
            "storage_capacity_gb": 40.0,
            "used_storage_gb": 15.0,
            "base_latency_ms": 8.0,
            "bandwidth_gbps": 4.5,
            "idle_power_watts": 120.0,
            "max_power_watts": 310.0,
        },
        {
            "node_id": "VM-N2",
            "vm_capacity": 10,
            "active_vms": 5,
            "cpu_utilization": 0.55,
            "memory_utilization": 0.51,
            "power_utilization": 0.48,
            "storage_capacity_gb": 44.0,
            "used_storage_gb": 19.5,
            "base_latency_ms": 9.5,
            "bandwidth_gbps": 4.0,
            "idle_power_watts": 130.0,
            "max_power_watts": 330.0,
        },
        {
            "node_id": "VM-N3",
            "vm_capacity": 14,
            "active_vms": 6,
            "cpu_utilization": 0.47,
            "memory_utilization": 0.44,
            "power_utilization": 0.40,
            "storage_capacity_gb": 48.0,
            "used_storage_gb": 16.0,
            "base_latency_ms": 7.5,
            "bandwidth_gbps": 5.0,
            "idle_power_watts": 110.0,
            "max_power_watts": 300.0,
        },
    ]

    example_requests = [
        {"request_id": "R1", "size_gb": 2.4, "cpu_demand": 0.06, "memory_demand": 0.05, "io_intensity": 0.50, "deadline_ms": 9000.0, "ttl_hours": 6.0},
        {"request_id": "R2", "size_gb": 3.2, "cpu_demand": 0.08, "memory_demand": 0.07, "io_intensity": 0.65, "deadline_ms": 12000.0, "ttl_hours": 10.0},
        {"request_id": "R3", "size_gb": 1.8, "cpu_demand": 0.05, "memory_demand": 0.04, "io_intensity": 0.40, "deadline_ms": 7000.0, "ttl_hours": 4.0},
        {"request_id": "R4", "size_gb": 4.5, "cpu_demand": 0.10, "memory_demand": 0.09, "io_intensity": 0.72, "deadline_ms": 15000.0, "ttl_hours": 18.0},
        {"request_id": "R5", "size_gb": 2.1, "cpu_demand": 0.07, "memory_demand": 0.05, "io_intensity": 0.55, "deadline_ms": 8500.0, "ttl_hours": 8.0},
    ]

    result = run_stamp_vm_simulation(example_nodes, example_requests, rebalance_rounds=2)
    print(result["algorithm"])
    print(result["description"])
    print("Accepted:", result["accepted_requests"])
    print("Rejected:", result["rejected_requests"])
    print("Migrations:", result["migrations"])
    for row in result["server_rows"]:
        print(row)
