"""Load balancer simulation — multiple algorithms side by side.

Simulates backend servers with varying health/load and shows how
different routing strategies distribute traffic.
"""

import time
import random
import threading
import hashlib
from collections import defaultdict


class Server:
    def __init__(self, name: str, weight: int = 1):
        self.name = name
        self.weight = weight
        self.healthy = True
        self.requests_handled = 0
        self.active_connections = 0
        self.total_latency_ms = 0.0
        self._base_latency = random.uniform(5, 50)  # simulated base latency

    def handle_request(self) -> dict:
        self.active_connections += 1
        latency = self._base_latency * (1 + self.active_connections * 0.1) + random.uniform(0, 10)
        self.requests_handled += 1
        self.total_latency_ms += latency
        self.active_connections -= 1
        return {"server": self.name, "latency_ms": round(latency, 1)}

    @property
    def avg_latency(self) -> float:
        if self.requests_handled == 0:
            return 0
        return round(self.total_latency_ms / self.requests_handled, 1)

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "weight": self.weight,
            "healthy": self.healthy,
            "requests_handled": self.requests_handled,
            "active_connections": self.active_connections,
            "avg_latency_ms": self.avg_latency,
        }

    def reset_stats(self):
        self.requests_handled = 0
        self.active_connections = 0
        self.total_latency_ms = 0.0


class LoadBalancer:
    """Supports multiple load balancing algorithms."""

    def __init__(self):
        self.servers: list[Server] = []
        self._rr_index = 0
        self._wrr_index = 0
        self._wrr_current_weight = 0
        self._lock = threading.Lock()
        self._request_log: list[dict] = []
        self._algo_stats: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))

    def add_server(self, name: str, weight: int = 1) -> Server:
        # Prevent duplicates
        for s in self.servers:
            if s.name == name:
                return s
        s = Server(name, weight)
        self.servers.append(s)
        return s

    def remove_server(self, name: str) -> bool:
        self.servers = [s for s in self.servers if s.name != name]
        return True

    def set_health(self, name: str, healthy: bool):
        for s in self.servers:
            if s.name == name:
                s.healthy = healthy

    def _healthy_servers(self) -> list[Server]:
        return [s for s in self.servers if s.healthy]

    # ── Algorithms ──────────────────────────────────────

    def round_robin(self) -> Server | None:
        healthy = self._healthy_servers()
        if not healthy:
            return None
        with self._lock:
            self._rr_index = self._rr_index % len(healthy)
            server = healthy[self._rr_index]
            self._rr_index += 1
        return server

    def weighted_round_robin(self) -> Server | None:
        healthy = self._healthy_servers()
        if not healthy:
            return None
        with self._lock:
            max_weight = max(s.weight for s in healthy)
            while True:
                self._wrr_index = (self._wrr_index + 1) % len(healthy)
                if self._wrr_index == 0:
                    self._wrr_current_weight -= 1
                    if self._wrr_current_weight <= 0:
                        self._wrr_current_weight = max_weight
                if healthy[self._wrr_index].weight >= self._wrr_current_weight:
                    return healthy[self._wrr_index]

    def least_connections(self) -> Server | None:
        healthy = self._healthy_servers()
        if not healthy:
            return None
        # In this synchronous simulation, active_connections is always 0,
        # so we use requests_handled as proxy for load
        return min(healthy, key=lambda s: s.requests_handled)

    def random_select(self) -> Server | None:
        healthy = self._healthy_servers()
        if not healthy:
            return None
        return random.choice(healthy)

    def ip_hash(self, client_ip: str) -> Server | None:
        healthy = self._healthy_servers()
        if not healthy:
            return None
        h = int(hashlib.md5(client_ip.encode()).hexdigest(), 16)
        return healthy[h % len(healthy)]

    def least_response_time(self) -> Server | None:
        healthy = self._healthy_servers()
        if not healthy:
            return None
        # Untried servers go first
        untried = [s for s in healthy if s.requests_handled == 0]
        if untried:
            return untried[0]
        # Pick from top candidates weighted by inverse latency
        # This avoids total starvation while still favoring fast servers
        sorted_servers = sorted(healthy, key=lambda s: s.avg_latency)
        # Give top half a chance, weighted toward fastest
        candidates = sorted_servers[:max(1, len(sorted_servers) // 2 + 1)]
        weights = [1.0 / (s.avg_latency + 1) for s in candidates]
        total_w = sum(weights)
        r = random.random() * total_w
        cumulative = 0
        for s, w in zip(candidates, weights):
            cumulative += w
            if r <= cumulative:
                return s
        return candidates[0]

    ALGORITHMS = {
        "round_robin": "Round Robin",
        "weighted_round_robin": "Weighted Round Robin",
        "least_connections": "Least Connections",
        "random": "Random",
        "ip_hash": "IP Hash",
        "least_response_time": "Least Response Time",
    }

    def route(self, algorithm: str, client_ip: str = "10.0.0.1") -> dict | None:
        algo_map = {
            "round_robin": lambda: self.round_robin(),
            "weighted_round_robin": lambda: self.weighted_round_robin(),
            "least_connections": lambda: self.least_connections(),
            "random": lambda: self.random_select(),
            "ip_hash": lambda: self.ip_hash(client_ip),
            "least_response_time": lambda: self.least_response_time(),
        }
        fn = algo_map.get(algorithm)
        if not fn:
            return None
        server = fn()
        if not server:
            return None
        result = server.handle_request()
        result["algorithm"] = algorithm
        self._algo_stats[algorithm][server.name] += 1

        with self._lock:
            self._request_log.append(result)
            if len(self._request_log) > 500:
                self._request_log = self._request_log[-500:]

        return result

    def simulate_batch(self, algorithm: str, count: int = 100) -> dict:
        results: dict[str, int] = defaultdict(int)
        total_latency = 0.0
        for i in range(count):
            ip = f"10.0.{random.randint(0,255)}.{random.randint(1,254)}"
            r = self.route(algorithm, client_ip=ip)
            if r:
                results[r["server"]] += 1
                total_latency += r["latency_ms"]
        return {
            "algorithm": algorithm,
            "count": count,
            "distribution": dict(results),
            "avg_latency_ms": round(total_latency / count, 1) if count > 0 else 0,
        }

    def get_stats(self) -> dict:
        return {
            "servers": [s.to_dict() for s in self.servers],
            "algorithm_stats": {k: dict(v) for k, v in self._algo_stats.items()},
            "total_requests": sum(s.requests_handled for s in self.servers),
        }

    def get_log(self, limit: int = 20) -> list[dict]:
        with self._lock:
            return self._request_log[-limit:]

    def reset(self):
        for s in self.servers:
            s.reset_stats()
        self._rr_index = 0
        self._wrr_index = 0
        self._wrr_current_weight = 0
        self._request_log.clear()
        self._algo_stats.clear()

    def reset_all(self):
        self.servers.clear()
        self.reset()
