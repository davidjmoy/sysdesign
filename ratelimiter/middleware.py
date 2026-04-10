"""Flask middleware that applies rate limiting to all requests."""

from flask import request, jsonify
from ratelimiter.limiter import RateLimiterStore

# Global rate limiter: 10 requests/second per IP, burst of 20
global_limiter = RateLimiterStore(
    algorithm="token_bucket", rate=10.0, capacity=20
)

# Paths exempt from rate limiting (static assets, the rate limiter's own demo)
EXEMPT_PREFIXES = (
    "/static/",
    "/flasgger_static/",
    "/apidocs",
    "/apispec",
    "/ratelimiter/",  # the demo pages and endpoints handle their own limiting
    "/chat/",         # chat polls frequently, exempt from global limit
    "/taskqueue/",    # task queue polls frequently
    "/caching/",      # caching demo does batch requests
    "/loadbalancer/", # load balancer does batch simulations
    "/notifications/", # SSE streams need long-lived connections
)


def init_rate_limiter(app):
    """Register hooks that enforce rate limiting."""

    @app.after_request
    def _add_rate_limit_headers(response):
        response.headers["X-RateLimit-Limit"] = str(global_limiter.capacity)
        return response

    @app.before_request
    def _rate_limit():
        # Skip exempt paths
        path = request.path
        if any(path.startswith(p) for p in EXEMPT_PREFIXES):
            return None

        key = request.remote_addr or "unknown"
        result = global_limiter.check(key)

        if not result["allowed"]:
            response = jsonify({
                "error": "Rate limit exceeded",
                "retry_after": result["retry_after"],
                "tokens_remaining": result.get("tokens_remaining", 0),
            })
            response.status_code = 429
            response.headers["Retry-After"] = str(result["retry_after"])
            response.headers["X-RateLimit-Remaining"] = "0"
            return response

        return None
