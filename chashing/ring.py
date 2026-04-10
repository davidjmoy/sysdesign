"""Consistent Hashing Ring implementation.

Supports virtual nodes (vnodes) for better key distribution
and minimal remapping when nodes are added or removed.
"""

import hashlib
import bisect


class ConsistentHashRing:
    def __init__(self, vnodes: int = 150):
        self._vnodes = vnodes
        self._ring: list[int] = []          # sorted list of hash positions
        self._ring_map: dict[int, str] = {}  # hash position → node name
        self._nodes: set[str] = set()

    # ── hashing ──────────────────────────────────────────────
    @staticmethod
    def _hash(key: str) -> int:
        """SHA-256 hash truncated to 32 bits for a manageable ring size."""
        return int(hashlib.sha256(key.encode()).hexdigest(), 16) % (2 ** 32)

    # ── node management ──────────────────────────────────────
    def add_node(self, node: str) -> dict:
        """Add a node with its virtual nodes. Returns remapping info."""
        if node in self._nodes:
            return {"added": node, "vnodes": 0, "remapped_keys": 0}

        self._nodes.add(node)
        positions = []
        for i in range(self._vnodes):
            vnode_key = f"{node}#vn{i}"
            h = self._hash(vnode_key)
            bisect.insort(self._ring, h)
            self._ring_map[h] = node
            positions.append(h)

        return {
            "added": node,
            "vnodes": self._vnodes,
            "positions_sample": positions[:5],
        }

    def remove_node(self, node: str) -> dict:
        """Remove a node and all its virtual nodes."""
        if node not in self._nodes:
            return {"error": f"Node '{node}' not found"}

        self._nodes.discard(node)
        removed = 0
        new_ring = []
        for h in self._ring:
            if self._ring_map.get(h) == node:
                del self._ring_map[h]
                removed += 1
            else:
                new_ring.append(h)
        self._ring = new_ring

        return {"removed": node, "vnodes_removed": removed}

    # ── key lookup ───────────────────────────────────────────
    def get_node(self, key: str) -> str | None:
        """Find which node a key maps to (clockwise walk)."""
        if not self._ring:
            return None

        h = self._hash(key)
        idx = bisect.bisect_right(self._ring, h)
        if idx == len(self._ring):
            idx = 0  # wrap around
        return self._ring_map[self._ring[idx]]

    def get_nodes_for_key(self, key: str, replicas: int = 3) -> list[str]:
        """Get N distinct nodes for replication (walk clockwise)."""
        if not self._ring:
            return []

        result = []
        h = self._hash(key)
        idx = bisect.bisect_right(self._ring, h)
        seen = set()

        for _ in range(len(self._ring)):
            pos = idx % len(self._ring)
            node = self._ring_map[self._ring[pos]]
            if node not in seen:
                seen.add(node)
                result.append(node)
                if len(result) == replicas:
                    break
            idx += 1

        return result

    # ── introspection ────────────────────────────────────────
    def get_distribution(self, sample_keys: list[str] | None = None) -> dict[str, int]:
        """Show how many keys each node owns from a sample."""
        if sample_keys is None:
            sample_keys = [f"key-{i}" for i in range(10000)]

        counts: dict[str, int] = {n: 0 for n in self._nodes}
        for key in sample_keys:
            node = self.get_node(key)
            if node:
                counts[node] += 1
        return counts

    @property
    def nodes(self) -> list[str]:
        return sorted(self._nodes)

    @property
    def ring_size(self) -> int:
        return len(self._ring)

    def summary(self) -> dict:
        return {
            "nodes": self.nodes,
            "node_count": len(self._nodes),
            "vnodes_per_node": self._vnodes,
            "total_ring_positions": self.ring_size,
        }
