from __future__ import annotations

from dataclasses import dataclass, field
from typing import List


@dataclass
class Request:
    request_id: int
    arrival_tick: int
    service_demand: float = 1.0


@dataclass
class CDLBServer:
    server_id: str
    queue_threshold: int
    service_rate: float
    service_time_ms: float = 1000.0
    queue: List[Request] = field(default_factory=list)
    _service_budget: float = 0.0
    processed_requests: int = 0
    delayed_requests: int = 0
    total_response_time_ms: float = 0.0
    redirected_in: int = 0
    redirected_out: int = 0
    total_service_time_ms: float = 0.0

    @property
    def current_queue_length(self) -> int:
        return len(self.queue)

    def free_queue_capacity(self) -> int:
        return self.queue_threshold - self.current_queue_length

    def process_tick(self, current_tick: int) -> None:
        self._service_budget += self.service_rate
        while self.queue and self._service_budget >= self.queue[0].service_demand:
            req = self.queue.pop(0)
            self._service_budget -= req.service_demand
            self.processed_requests += 1
            response_ticks = max(1, current_tick - req.arrival_tick + 1)
            self.total_response_time_ms += response_ticks * self.service_time_ms
            self.total_service_time_ms += (req.service_demand / self.service_rate) * self.service_time_ms

    def enqueue(self, request: Request, delayed: bool) -> None:
        self.queue.append(request)
        if delayed:
            self.delayed_requests += 1


def _fitness(server: CDLBServer, alpha_1: float, alpha_2: float) -> float:
    delta_m = server.free_queue_capacity()
    return (alpha_1 * delta_m) + (alpha_2 * server.service_rate)


def _find_server(servers: List[CDLBServer], current_index: int, alpha_1: float, alpha_2: float) -> int | None:
    candidates = []
    for idx, server in enumerate(servers):
        if idx == current_index:
            continue
        if server.current_queue_length < server.queue_threshold:
            candidates.append((idx, _fitness(server, alpha_1, alpha_2)))
    if not candidates:
        return None
    return max(candidates, key=lambda item: (item[1], servers[item[0]].free_queue_capacity(), servers[item[0]].service_rate))[0]


def run_cdlb_simulation(
    queue_thresholds: List[int],
    service_rates: List[float],
    requests_per_tick: List[int],
    service_time_ms: float = 1000.0,
    alpha_1: float = 0.5,
    alpha_2: float = 0.5,
) -> dict:
    servers = [
        CDLBServer(
            server_id=f"S{i + 1}",
            queue_threshold=queue_thresholds[i],
            service_rate=service_rates[i],
            service_time_ms=service_time_ms,
        )
        for i in range(len(queue_thresholds))
    ]

    request_id = 1
    total_requests = 0

    for tick, arrivals in enumerate(requests_per_tick, start=1):
        for server in servers:
            server.process_tick(tick)

        for offset in range(arrivals):
            total_requests += 1
            request = Request(request_id=request_id, arrival_tick=tick)
            request_id += 1
            home_index = (tick + offset - 1) % len(servers)
            home_server = servers[home_index]

            overloaded = home_server.current_queue_length >= home_server.queue_threshold
            if not overloaded:
                home_server.enqueue(request, delayed=home_server.current_queue_length > 0)
                continue

            target_index = _find_server(servers, home_index, alpha_1=alpha_1, alpha_2=alpha_2)
            if target_index is None:
                home_server.enqueue(request, delayed=True)
                continue

            home_server.redirected_out += 1
            target = servers[target_index]
            target.redirected_in += 1
            target.enqueue(request, delayed=target.current_queue_length > 0)

    final_tick = len(requests_per_tick)
    while any(server.queue for server in servers):
        final_tick += 1
        for server in servers:
            server.process_tick(final_tick)

    overall_time_ms = final_tick * service_time_ms
    utilization_values = [
        (server.total_service_time_ms / overall_time_ms) * 100 if overall_time_ms else 0.0
        for server in servers
    ]

    return {
        "algorithm": "Paper1-CDLB",
        "domain": "request-routing",
        "total_requests": total_requests,
        "completed_requests": sum(server.processed_requests for server in servers),
        "delayed_requests": sum(server.delayed_requests for server in servers),
        "overall_response_time_ms": round(sum(server.total_response_time_ms for server in servers), 2),
        "average_server_utilization_pct": round(sum(utilization_values) / len(utilization_values), 2),
        "redirected_requests": sum(server.redirected_in for server in servers),
        "server_rows": [
            {
                "server_id": server.server_id,
                "queue_threshold": server.queue_threshold,
                "service_rate": server.service_rate,
                "processed_requests": server.processed_requests,
                "delayed_requests": server.delayed_requests,
                "redirected_in": server.redirected_in,
                "redirected_out": server.redirected_out,
                "final_queue_length": server.current_queue_length,
                "utilization_pct": round(utilization_values[idx], 2),
            }
            for idx, server in enumerate(servers)
        ],
    }
