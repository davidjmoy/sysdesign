from flask import Blueprint, request, jsonify
from loadbalancer.balancer import LoadBalancer

lb_bp = Blueprint("loadbalancer", __name__)
lb = LoadBalancer()
_server_counter = 0
_counter_lock = __import__('threading').Lock()


@lb_bp.route("/api/servers/add", methods=["POST"])
def auto_add_server():
    """Add a server with auto-generated name
    ---
    tags:
      - Load Balancer
    responses:
      201:
        description: Server added
    """
    global _server_counter
    with _counter_lock:
        _server_counter += 1
        name = f"server-{_server_counter}"
    s = lb.add_server(name)
    return jsonify(s.to_dict()), 201


@lb_bp.route("/api/servers", methods=["POST"])
def add_server():
    """Add a backend server
    ---
    tags:
      - Load Balancer
    parameters:
      - in: body
        name: body
        schema:
          type: object
          properties:
            name:
              type: string
              example: "server-1"
            weight:
              type: integer
              example: 1
    responses:
      201:
        description: Server added
    """
    data = request.get_json(silent=True) or {}
    name = data.get("name", "").strip()
    if not name:
        return jsonify({"error": "name is required"}), 400
    weight = max(1, min(10, data.get("weight", 1)))
    s = lb.add_server(name, weight)
    return jsonify(s.to_dict()), 201


@lb_bp.route("/api/servers/<name>", methods=["DELETE"])
def remove_server(name):
    """Remove a server
    ---
    tags:
      - Load Balancer
    parameters:
      - in: path
        name: name
        type: string
        required: true
    responses:
      200:
        description: Removed
    """
    lb.remove_server(name)
    return jsonify({"removed": name})


@lb_bp.route("/api/servers/<name>/health", methods=["PUT"])
def set_health(name):
    """Set server health
    ---
    tags:
      - Load Balancer
    parameters:
      - in: path
        name: name
        type: string
        required: true
      - in: body
        name: body
        schema:
          type: object
          properties:
            healthy:
              type: boolean
    responses:
      200:
        description: Updated
    """
    data = request.get_json(silent=True) or {}
    lb.set_health(name, data.get("healthy", True))
    return jsonify({"name": name, "healthy": data.get("healthy", True)})


@lb_bp.route("/api/route", methods=["POST"])
def route_request():
    """Route a single request
    ---
    tags:
      - Load Balancer
    parameters:
      - in: body
        name: body
        schema:
          type: object
          properties:
            algorithm:
              type: string
              enum: [round_robin, weighted_round_robin, least_connections, random, ip_hash, least_response_time]
              example: "round_robin"
    responses:
      200:
        description: Routed request
    """
    data = request.get_json(silent=True) or {}
    algo = data.get("algorithm", "round_robin")
    ip = request.remote_addr or "10.0.0.1"
    result = lb.route(algo, client_ip=ip)
    if not result:
        return jsonify({"error": "No healthy servers"}), 503
    return jsonify(result)


@lb_bp.route("/api/simulate", methods=["POST"])
def simulate():
    """Simulate a batch of requests
    ---
    tags:
      - Load Balancer
    parameters:
      - in: body
        name: body
        schema:
          type: object
          properties:
            algorithm:
              type: string
              enum: [round_robin, weighted_round_robin, least_connections, random, ip_hash, least_response_time]
            count:
              type: integer
              example: 100
    responses:
      200:
        description: Simulation results
    """
    data = request.get_json(silent=True) or {}
    algo = data.get("algorithm", "round_robin")
    count = max(1, min(1000, data.get("count", 100)))
    result = lb.simulate_batch(algo, count)
    return jsonify(result)


@lb_bp.route("/api/stats")
def stats():
    """Get load balancer stats
    ---
    tags:
      - Load Balancer
    responses:
      200:
        description: Stats
    """
    return jsonify(lb.get_stats())


@lb_bp.route("/api/reset", methods=["POST"])
def reset():
    """Reset stats (keep servers)
    ---
    tags:
      - Load Balancer
    responses:
      200:
        description: Reset
    """
    data = request.get_json(silent=True) or {}
    if data.get("full"):
        lb.reset_all()
        global _server_counter
        with _counter_lock:
            _server_counter = 0
    else:
        lb.reset()
    return jsonify({"status": "reset"})
