from flask import Blueprint, request, jsonify
from ratelimiter.limiter import TokenBucket, SlidingWindowCounter

ratelimiter_bp = Blueprint("ratelimiter", __name__)

# Dedicated demo limiter (separate from the global one) — strict 1 req/s, no burst
demo_limiter = TokenBucket(rate=1.0, capacity=1)


@ratelimiter_bp.route("/api/test", methods=["POST"])
def test_request():
    """Send a test request through the rate limiter
    ---
    tags:
      - Rate Limiter
    responses:
      200:
        description: Request allowed
        schema:
          type: object
          properties:
            allowed:
              type: boolean
            tokens_remaining:
              type: number
            retry_after:
              type: number
      429:
        description: Rate limited
    """
    result = demo_limiter.allow()
    if result["allowed"]:
        return jsonify({
            "allowed": True,
            "tokens_remaining": result["tokens_remaining"],
            "message": "Request accepted",
        })
    else:
        resp = jsonify({
            "allowed": False,
            "tokens_remaining": 0,
            "retry_after": result["retry_after"],
            "message": "Rate limited — too many requests",
        })
        resp.status_code = 429
        resp.headers["Retry-After"] = str(result["retry_after"])
        return resp


@ratelimiter_bp.route("/api/status")
def limiter_status():
    """Get current rate limiter status
    ---
    tags:
      - Rate Limiter
    responses:
      200:
        description: Limiter info
    """
    return jsonify(demo_limiter.summary())


@ratelimiter_bp.route("/api/reset", methods=["POST"])
def reset_limiter():
    """Reset the demo rate limiter
    ---
    tags:
      - Rate Limiter
    responses:
      200:
        description: Limiter reset
    """
    global demo_limiter
    demo_limiter = TokenBucket(rate=1.0, capacity=1)
    return jsonify({"status": "reset", "tokens": 1.0})
