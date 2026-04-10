from flask import Blueprint, request, jsonify

try:
    from chashing.ring import ConsistentHashRing
except ImportError:
    from ring import ConsistentHashRing

chashing_bp = Blueprint("chashing", __name__)

# Global ring instance (in-memory demo)
ring = ConsistentHashRing(vnodes=150)


# ---------- Ring status ----------
@chashing_bp.route("/api/ring", methods=["GET"])
def ring_status():
    """Get current ring status
    ---
    tags:
      - Consistent Hashing
    responses:
      200:
        description: Ring summary
        schema:
          type: object
          properties:
            nodes:
              type: array
              items:
                type: string
            node_count:
              type: integer
            vnodes_per_node:
              type: integer
            total_ring_positions:
              type: integer
    """
    return jsonify(ring.summary())


# ---------- Add node ----------
@chashing_bp.route("/api/ring/nodes", methods=["POST"])
def add_node():
    """Add a node to the hash ring
    ---
    tags:
      - Consistent Hashing
    parameters:
      - in: body
        name: body
        required: true
        schema:
          type: object
          required:
            - node
          properties:
            node:
              type: string
              example: "server-1"
    responses:
      201:
        description: Node added
      400:
        description: Missing node name
    """
    data = request.get_json(silent=True)
    if not data or "node" not in data:
        return jsonify({"error": "node is required"}), 400

    node = data["node"].strip()
    if not node:
        return jsonify({"error": "node must be non-empty"}), 400

    result = ring.add_node(node)
    return jsonify(result), 201


# ---------- Remove node ----------
@chashing_bp.route("/api/ring/nodes/<node>", methods=["DELETE"])
def remove_node(node):
    """Remove a node from the hash ring
    ---
    tags:
      - Consistent Hashing
    parameters:
      - in: path
        name: node
        type: string
        required: true
        example: "server-1"
    responses:
      200:
        description: Node removed
      404:
        description: Node not found
    """
    result = ring.remove_node(node)
    if "error" in result:
        return jsonify(result), 404
    return jsonify(result)


# ---------- Lookup key ----------
@chashing_bp.route("/api/ring/lookup/<key>", methods=["GET"])
def lookup_key(key):
    """Find which node a key maps to
    ---
    tags:
      - Consistent Hashing
    parameters:
      - in: path
        name: key
        type: string
        required: true
        example: "user:1234"
      - in: query
        name: replicas
        type: integer
        required: false
        default: 1
        description: "Number of replica nodes to return (for replication)"
    responses:
      200:
        description: Node assignment
      404:
        description: Ring is empty
    """
    replicas = request.args.get("replicas", 1, type=int)
    replicas = max(1, min(replicas, len(ring.nodes)))

    if not ring.nodes:
        return jsonify({"error": "Ring is empty — add nodes first"}), 404

    if replicas == 1:
        node = ring.get_node(key)
        return jsonify({"key": key, "node": node})
    else:
        nodes = ring.get_nodes_for_key(key, replicas=replicas)
        return jsonify({"key": key, "primary": nodes[0], "replicas": nodes})


# ---------- Distribution ----------
@chashing_bp.route("/api/ring/distribution", methods=["GET"])
def distribution():
    """Show key distribution across nodes
    ---
    tags:
      - Consistent Hashing
    parameters:
      - in: query
        name: sample_size
        type: integer
        required: false
        default: 10000
        description: "Number of random keys to sample"
    responses:
      200:
        description: Distribution counts per node
      404:
        description: Ring is empty
    """
    if not ring.nodes:
        return jsonify({"error": "Ring is empty — add nodes first"}), 404

    sample_size = request.args.get("sample_size", 10000, type=int)
    sample_size = max(100, min(sample_size, 100000))
    sample_keys = [f"key-{i}" for i in range(sample_size)]

    counts = ring.get_distribution(sample_keys)
    total = sum(counts.values())

    dist = {}
    for node, count in sorted(counts.items()):
        dist[node] = {
            "keys": count,
            "percent": round(count / total * 100, 1) if total else 0,
        }

    ideal = round(100 / len(ring.nodes), 1) if ring.nodes else 0
    return jsonify({
        "sample_size": sample_size,
        "ideal_percent": ideal,
        "distribution": dist,
    })


# ---------- Reset ----------
@chashing_bp.route("/api/ring/reset", methods=["POST"])
def reset_ring():
    """Reset the ring (remove all nodes)
    ---
    tags:
      - Consistent Hashing
    parameters:
      - in: body
        name: body
        required: false
        schema:
          type: object
          properties:
            vnodes:
              type: integer
              example: 150
              description: "Virtual nodes per real node (default 150)"
    responses:
      200:
        description: Ring reset
    """
    global ring
    data = request.get_json(silent=True) or {}
    vnodes = data.get("vnodes", 150)
    ring = ConsistentHashRing(vnodes=vnodes)
    return jsonify({"status": "reset", "vnodes_per_node": vnodes})
