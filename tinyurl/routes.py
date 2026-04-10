from flask import Blueprint, request, redirect, jsonify
from urllib.parse import urlparse

try:
    from tinyurl.models import save_url, get_url, get_stats, code_exists, get_db
    from tinyurl.codec import generate_code
    from tinyurl.cache import url_cache
except ImportError:
    from models import save_url, get_url, get_stats, code_exists, get_db
    from codec import generate_code
    from cache import url_cache

tinyurl_bp = Blueprint("tinyurl", __name__, template_folder="templates")


def _is_valid_url(url: str) -> bool:
    parsed = urlparse(url)
    return parsed.scheme in ("http", "https") and bool(parsed.netloc)


def _increment_clicks(short_code: str):
    conn = get_db()
    conn.execute(
        "UPDATE urls SET clicks = clicks + 1 WHERE short_code = ?", (short_code,)
    )
    conn.commit()
    conn.close()


# ---------- Create short URL ----------
@tinyurl_bp.route("/api/urls", methods=["POST"])
def shorten():
    """Create a short URL
    ---
    tags:
      - TinyURL
    parameters:
      - in: body
        name: body
        required: true
        schema:
          type: object
          required:
            - long_url
          properties:
            long_url:
              type: string
              example: "https://www.example.com/very/long/path"
            custom_alias:
              type: string
              example: "mylink"
              description: "Optional alphanumeric alias (max 16 chars)"
            ttl_seconds:
              type: integer
              example: 3600
              description: "Optional expiration in seconds"
    responses:
      201:
        description: Short URL created
        schema:
          type: object
          properties:
            short_url:
              type: string
            short_code:
              type: string
      400:
        description: Invalid input
      409:
        description: Custom alias already taken
    """
    data = request.get_json(silent=True)
    if not data or "long_url" not in data:
        return jsonify({"error": "long_url is required"}), 400

    long_url = data["long_url"].strip()
    if not _is_valid_url(long_url):
        return jsonify({"error": "Invalid URL (must start with http/https)"}), 400

    custom_alias = data.get("custom_alias")
    ttl_seconds = data.get("ttl_seconds")

    if custom_alias:
        if len(custom_alias) > 16 or not custom_alias.isalnum():
            return jsonify({"error": "Alias must be alphanumeric, max 16 chars"}), 400
        if code_exists(custom_alias):
            return jsonify({"error": "Alias already taken"}), 409
        short_code = custom_alias
    else:
        for _ in range(5):
            short_code = generate_code(long_url)
            if not code_exists(short_code):
                break
        else:
            return jsonify({"error": "Could not generate unique code"}), 500

    save_url(short_code, long_url, ttl_seconds)
    url_cache.put(short_code, long_url)

    base = request.host_url.rstrip("/")
    return jsonify({
        "short_url": f"{base}/{short_code}",
        "short_code": short_code,
    }), 201


# ---------- Redirect ----------
@tinyurl_bp.route("/r/<short_code>")
def do_redirect(short_code):
    """Redirect to original URL
    ---
    tags:
      - TinyURL
    parameters:
      - in: path
        name: short_code
        type: string
        required: true
        example: "aB3kZ90"
    responses:
      302:
        description: Redirect to the original long URL
      404:
        description: Short code not found
    """
    if not short_code.isalnum() or len(short_code) > 16:
        return jsonify({"error": "Invalid short code"}), 400

    cached = url_cache.get(short_code)
    if cached:
        _increment_clicks(short_code)
        return redirect(cached, code=302)

    record = get_url(short_code)
    if record is None:
        return jsonify({"error": "Short URL not found"}), 404

    url_cache.put(short_code, record["long_url"])
    return redirect(record["long_url"], code=302)


# ---------- Stats ----------
@tinyurl_bp.route("/api/urls/<short_code>/stats")
def stats(short_code):
    """Get click stats for a short URL
    ---
    tags:
      - TinyURL
    parameters:
      - in: path
        name: short_code
        type: string
        required: true
        example: "aB3kZ90"
    responses:
      200:
        description: URL statistics
        schema:
          type: object
          properties:
            short_code:
              type: string
            long_url:
              type: string
            clicks:
              type: integer
            created_at:
              type: number
            expires_at:
              type: number
      404:
        description: Short code not found
    """
    record = get_stats(short_code)
    if record is None:
        return jsonify({"error": "Not found"}), 404

    return jsonify({
        "short_code": record["short_code"],
        "long_url": record["long_url"],
        "clicks": record["clicks"],
        "created_at": record["created_at"],
        "expires_at": record["expires_at"],
    })
