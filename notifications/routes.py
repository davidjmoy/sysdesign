import json
import queue
from flask import Blueprint, request, jsonify, Response, stream_with_context
from notifications.hub import NotificationHub

notif_bp = Blueprint("notifications", __name__)
hub = NotificationHub()

VALID_TYPES = ["info", "success", "warning", "error", "alert"]
VALID_PRIORITIES = ["low", "normal", "high", "critical"]


# ---------- SSE Stream ----------
@notif_bp.route("/api/stream/<channel>")
def sse_stream(channel):
    """Subscribe to real-time notifications via SSE
    ---
    tags:
      - Notifications
    parameters:
      - in: path
        name: channel
        type: string
        required: true
        description: "Channel to subscribe to (or 'all' for everything)"
    responses:
      200:
        description: SSE event stream
    """
    q = hub.subscribe(channel)

    def generate():
        # Send initial connected event
        yield f"event: connected\ndata: {json.dumps({'channel': channel})}\n\n"
        try:
            while True:
                try:
                    notif = q.get(timeout=30)
                    data = json.dumps(notif.to_dict())
                    yield f"event: notification\ndata: {data}\n\n"
                except queue.Empty:
                    # Send keepalive
                    yield ": keepalive\n\n"
        except GeneratorExit:
            hub.unsubscribe(channel, q)

    return Response(
        stream_with_context(generate()),
        mimetype="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
            "Connection": "keep-alive",
        },
    )


# ---------- Publish ----------
@notif_bp.route("/api/publish", methods=["POST"])
def publish():
    """Publish a notification
    ---
    tags:
      - Notifications
    parameters:
      - in: body
        name: body
        required: true
        schema:
          type: object
          required: [channel, title]
          properties:
            channel:
              type: string
              example: "alerts"
            type:
              type: string
              enum: [info, success, warning, error, alert]
              example: "info"
            title:
              type: string
              example: "Server deployed"
            body:
              type: string
              example: "v2.1 is now live"
            priority:
              type: string
              enum: [low, normal, high, critical]
              example: "normal"
            sender:
              type: string
              example: "deploy-bot"
    responses:
      201:
        description: Notification published
    """
    data = request.get_json(silent=True) or {}
    channel = data.get("channel", "general").strip()
    title = data.get("title", "").strip()
    if not title:
        return jsonify({"error": "title is required"}), 400

    ntype = data.get("type", "info")
    if ntype not in VALID_TYPES:
        ntype = "info"
    priority = data.get("priority", "normal")
    if priority not in VALID_PRIORITIES:
        priority = "normal"

    notif = hub.publish(
        channel=channel,
        ntype=ntype,
        title=title,
        body=data.get("body", ""),
        priority=priority,
        sender=data.get("sender", "user"),
    )
    return jsonify(notif.to_dict()), 201


# ---------- Simulate ----------
@notif_bp.route("/api/simulate", methods=["POST"])
def simulate():
    """Simulate a burst of notifications
    ---
    tags:
      - Notifications
    parameters:
      - in: body
        name: body
        schema:
          type: object
          properties:
            count:
              type: integer
              example: 5
    responses:
      200:
        description: Simulated
    """
    import random
    data = request.get_json(silent=True) or {}
    count = max(1, min(50, data.get("count", 5)))

    samples = [
        ("orders", "success", "New order received", "Order #4821 - $149.99", "normal"),
        ("users", "info", "New user signup", "alice@example.com joined", "low"),
        ("deploys", "success", "Deployment complete", "v2.4.1 rolled out to prod", "normal"),
        ("deploys", "info", "Build started", "Pipeline #892 triggered", "low"),
        ("orders", "success", "Payment processed", "Order #4820 confirmed", "normal"),
        ("users", "success", "User verified", "bob@example.com email confirmed", "low"),
        ("orders", "info", "Item shipped", "Order #4819 tracking: 1Z999AA10", "normal"),
        ("users", "info", "Profile updated", "charlie changed their avatar", "low"),
        ("deploys", "success", "Tests passed", "Pipeline #893 - all green", "normal"),
        ("orders", "info", "Review posted", "5-star review on Widget Pro", "low"),
        ("users", "success", "Subscription renewed", "Pro plan - $9.99/mo", "normal"),
        ("deploys", "info", "Cache cleared", "CDN cache purged for /api/*", "low"),
    ]

    sent = []
    for _ in range(count):
        ch, ntype, title, body, prio = random.choice(samples)
        notif = hub.publish(ch, ntype, title, body, prio, "simulator")
        sent.append(notif.to_dict())

    return jsonify({"sent": len(sent), "notifications": sent})


# ---------- History / Stats ----------
@notif_bp.route("/api/history")
def history():
    """Get notification history
    ---
    tags:
      - Notifications
    parameters:
      - in: query
        name: channel
        type: string
        required: false
    responses:
      200:
        description: History
    """
    channel = request.args.get("channel")
    limit = request.args.get("limit", 50, type=int)
    return jsonify(hub.get_history(channel, limit=limit))


@notif_bp.route("/api/channels")
def channels():
    """List channels
    ---
    tags:
      - Notifications
    responses:
      200:
        description: Channels
    """
    return jsonify(hub.get_channels())


@notif_bp.route("/api/stats")
def stats():
    """Get notification stats
    ---
    tags:
      - Notifications
    responses:
      200:
        description: Stats
    """
    return jsonify(hub.get_stats())


@notif_bp.route("/api/reset", methods=["POST"])
def reset():
    """Reset notification history
    ---
    tags:
      - Notifications
    responses:
      200:
        description: Reset
    """
    hub.clear()
    return jsonify({"status": "reset"})
