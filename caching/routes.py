import random
from flask import Blueprint, request, jsonify
from caching.cache import CacheManager

caching_bp = Blueprint("caching", __name__)
manager = CacheManager()


@caching_bp.route("/api/lookup/<key>")
def lookup(key):
    """Look up a key through all caches and compare
    ---
    tags:
      - Caching
    parameters:
      - in: path
        name: key
        type: string
        required: true
        example: "key:42"
    responses:
      200:
        description: Lookup results per cache policy
    """
    result = manager.lookup(key)
    return jsonify(result)


@caching_bp.route("/api/lookup/random", methods=["POST"])
def random_lookup():
    """Look up a random key (simulates real traffic)
    ---
    tags:
      - Caching
    parameters:
      - in: body
        name: body
        schema:
          type: object
          properties:
            distribution:
              type: string
              enum: [uniform, zipf, hotspot]
              example: "zipf"
              description: "Key access pattern"
    responses:
      200:
        description: Lookup result
    """
    data = request.get_json(silent=True) or {}
    dist = data.get("distribution", "zipf")

    if dist == "uniform":
        key = f"key:{random.randint(0, 999)}"
    elif dist == "hotspot":
        # 80% of requests hit 20% of keys
        if random.random() < 0.8:
            key = f"key:{random.randint(0, 199)}"
        else:
            key = f"key:{random.randint(200, 999)}"
    else:  # zipf-like
        # Power-law: lower keys are exponentially more popular
        rank = int(random.paretovariate(1.5))
        key = f"key:{min(rank, 999)}"

    result = manager.lookup(key)
    return jsonify(result)


@caching_bp.route("/api/batch", methods=["POST"])
def batch_lookup():
    """Run a batch of random lookups
    ---
    tags:
      - Caching
    parameters:
      - in: body
        name: body
        schema:
          type: object
          properties:
            count:
              type: integer
              example: 50
            distribution:
              type: string
              enum: [uniform, zipf, hotspot]
              example: "zipf"
    responses:
      200:
        description: Batch results summary
    """
    data = request.get_json(silent=True) or {}
    count = max(1, min(200, data.get("count", 50)))
    dist = data.get("distribution", "zipf")

    for _ in range(count):
        if dist == "uniform":
            key = f"key:{random.randint(0, 999)}"
        elif dist == "hotspot":
            if random.random() < 0.8:
                key = f"key:{random.randint(0, 199)}"
            else:
                key = f"key:{random.randint(200, 999)}"
        else:
            rank = int(random.paretovariate(1.5))
            key = f"key:{min(rank, 999)}"
        manager.lookup(key)

    return jsonify({"processed": count, "distribution": dist, "stats": manager.get_stats()})


@caching_bp.route("/api/stats")
def stats():
    """Get cache stats for all policies
    ---
    tags:
      - Caching
    responses:
      200:
        description: Per-cache statistics
    """
    return jsonify(manager.get_stats())


@caching_bp.route("/api/log")
def log():
    """Get recent lookup log
    ---
    tags:
      - Caching
    responses:
      200:
        description: Recent lookups
    """
    return jsonify(manager.get_log())


@caching_bp.route("/api/reset", methods=["POST"])
def reset():
    """Reset all caches
    ---
    tags:
      - Caching
    parameters:
      - in: body
        name: body
        schema:
          type: object
          properties:
            capacity:
              type: integer
              example: 50
    responses:
      200:
        description: Reset complete
    """
    data = request.get_json(silent=True) or {}
    capacity = max(5, min(500, data.get("capacity", 50)))
    manager.reset(capacity)
    return jsonify({"status": "reset", "capacity": capacity})
